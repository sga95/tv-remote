# Bluetooth: who turns it on again, and why that matters

Public version. No address, serial or radio address of the TV appears; only Android package names, which are the same on every TV of the kind, and public CVE numbers. The nights are counted; their hours are left out.

The remote can keep Bluetooth off ([Kept choices](../panels.md#the-security-panel)): it asks the TV every 5 seconds and sets Bluetooth off again at once. This page records what turns it on again on the tested TV (Android 14, MediaTek chip, security patch 2025-07), what was tried to stop that on the TV itself, what is known about why, and why keeping it off is worth it.

## What turns it on

The TV restarted by itself during the night. One morning of December 2026 the remote (3.0.2) found Bluetooth on again, set it off and wrote in the owner panel:

```
TV changed by itself: Bluetooth was on again (TV start reason: reboot; turned on by: com.mediatek.tv.factory, application request) after a TV restart
```

It is not a one-off. The remote's `tv-changes.log` on the Pi has one line for each of the eight restarts of 6 to 13 December: the TV restarted by itself every night or early in the morning, and every time Bluetooth was on again and was set back. The app was named only from the eighth, when 3.0.2 began asking the TV why.

"Turned on by" is the newest line of the TV's own Bluetooth enable log (`dumpsys bluetooth_manager`, filtered on the TV). `com.mediatek.tv.factory` is a package named after MediaTek, the maker of the TV's chip. On 30 December 2026 MediaTek's product security team wrote that the Bluetooth behaviour on this TV is implemented by the maker of the TV, not by MediaTek, and pointed to the contact form of Philips. So the name tells where the package comes from, not who decided what it does. The package is found on other MediaTek TVs too, for example in the package list of an Android 9 TV reported to [cleanyourtv-app](https://github.com/udhaykumarbala/cleanyourtv-app/issues/18624).

## Two weeks later: the whole log, 28 December 2026

The owner read the whole `tv-changes.log` on the Pi, and the TV's own list of its restarts, on 28 December. Every line on Bluetooth, in order and without the hours:

| When it was found on | Start reason the TV gives | Turned on by |
| --- | --- | --- |
| the first seven nights in a row | not asked yet | not asked yet |
| the eighth night | `reboot` | `com.mediatek.tv.factory` |
| a line with a wrong date, see below | `reboot` | `com.mediatek.tv.factory` |
| two nights in a row, after a pause of eight days | `reboot` | `com.mediatek.tv.factory` |
| a restart asked on purpose, see below | `reboot,shell` | `com.mediatek.tv.factory` |
| two more nights in a row | `reboot` | `com.mediatek.tv.factory` |

- **Twelve nights out of twenty-three**, 6 to 28 December, after a restart nobody asked for. The first eight in a row, then not every night.
- **The same app seven times out of seven**, since the remote asks.
- **Two lines are not in the twelve.** Once the restart was asked over adb: the TV writes `reboot,shell` for those, so the plain `reboot` of the nights is not the remote. The line with a wrong date was written when the remote started, on a Raspberry Pi that did not have the right time yet; it stands between the eighth night and the ninth.
- **What `reboot` says:** little. For Android it is [a catch-all](https://source.android.com/docs/core/architecture/bootloader/boot-reason), used when nothing more precise is known; a crash of the kernel or the watchdog have words of their own. Who asks for the restart at night is still not known.
- **What the log cannot say.** It has a line only when Bluetooth is found on. For eight days in the middle there is none: either the TV did not restart, or Bluetooth stayed off, or the remote could not see it. The TV's own list goes back a few days only: four restarts, and for one of them the log has no line. So "at every start", as written here before, was more than the log shows.
- **How long it stays on.** From the start of the TV to the line in the log: under a minute twice, and **71 minutes once**. The TV's own list says the same (`dumpsys bluetooth_manager`): `Enabled due to APPLICATION_REQUEST by com.mediatek.tv.factory`, then `Disabled` 70 minutes and 50 seconds later. The remote acts on the first answer it gets after a restart, and its line in the log comes 4 seconds after that: so for 71 minutes it asked every 5 seconds and got none. Whether the TV's network was asleep or the link on the remote's side was stuck is not known yet.

## What that app is

Read on the TV, read-only, on 14 December 2026 (`dumpsys package com.mediatek.tv.factory` and `appops get com.mediatek.tv.factory`, filtered):

| Seen | What it means |
| --- | --- |
| shared user `android.uid.system/1000` | it runs as Android's own system user |
| flags `SYSTEM` and `PERSISTENT` | it is part of the system image, starts with the TV and is kept running |
| `BLUETOOTH`, `BLUETOOTH_ADMIN` and `BLUETOOTH_PRIVILEGED` granted; `BLUETOOTH_CONNECT`, `BLUETOOTH_SCAN` and `BLUETOOTH_ADVERTISE` granted with the flag `SYSTEM_FIXED` | its Bluetooth permissions are fixed by the system: neither the TV menu nor adb can take them away |
| app ops `BLUETOOTH_CONNECT` and `BLUETOOTH_SCAN`: `allow` | nothing limits it |

## What was tried on the TV

- **Take the permission away from that app alone.** Not possible: the permissions are fixed by the system (above). Not tried.
- **Android's own Bluetooth ban**, the user restriction `no_bluetooth` that work phones use: `pm set-user-restriction --user 0 no_bluetooth 1` over adb. **Refused by the TV**: `java.lang.SecurityException: You need MANAGE_USERS permission to: setUserRestriction`. Nothing changed: no restriction was set and Bluetooth stayed off.
- **Not tried, on purpose:**
  - Disabling the factory app: it runs as the system user and is kept running, and on MediaTek TVs the `com.mediatek.*` apps run TV functions; a TV clean-up guide says to keep them on: "`com.mediatek.*`, `com.oneplus.tv.factory`, `com.oneplus.tv.remote`: the remote's buttons, the input key, the tuner and HDMI" ([tv-detox](https://github.com/Ansub/tv-detox)). The risk is a TV that no longer starts or works right.
  - Making the remote the TV's administrator (Android's "device owner"): Android allows it only on a device with no account, a Google TV has one, and it would need an app installed on the TV, which this remote never does.
  - Disabling Android's Bluetooth stack itself: reported in a forum to keep Bluetooth off on a TCL TV (see below); not tried here, and it stops every Bluetooth remote, headphone and speaker.

## Why the TV does it

Neither MediaTek nor Google explains it in public: a search on 14 December 2026 found no document. MediaTek's own answer of 30 December 2026 is that the TV maker implements it. The likely reason, an inference that is **not confirmed**: many TV remotes send part of their keys over Bluetooth, so a TV that starts with Bluetooth off could not be steered by its own remote, and nobody could turn Bluetooth back on from it. Turning Bluetooth on at every start keeps such a remote working, whatever the owner chose.

Owners of other TVs describe the same. These are forum posts found by a web search on 14 December 2026; the pages could not be opened from the session that wrote this page, so they are listed as the search quoted them, unchecked:

- On a Sony Android TV, Bluetooth switched off turns itself on again, also after a restart ([Sony community](https://community.sony.co.uk/t5/android-tv/disabled-wifi-and-bluetooth-re-enable-themselves-automatically/td-p/2191718)).
- On an Android TV box, an answer says turning Bluetooth off is not a solution because the remote uses it ([Android TV community](https://support.google.com/androidtv/thread/218580002/not-able-to-turn-off-bluetooth-pairing-mode-in-settings?hl=en)).
- On the Google TV remote, an answer says the arrows, Home, Back and Select go over Bluetooth, volume and power over infrared ([Google Home community](https://support.google.com/googlehome/thread/446068671/google-tv-remote-keeps-disconnecting-from-the-device-and-losing-bluetooth-connection-3-devices?hl=en)).
- On a TCL TV, a user kept Bluetooth off by disabling the Bluetooth system package over adb ([XDA forums](https://xdaforums.com/t/disable-permanently-bluetooth-discovery.4491137/)).

So the behaviour serves the TV's own remote, not security. For an owner who steers the TV from the phone, as with this remote, it only reopens the radio.

## Why keeping it off matters

The [Android Security Bulletins](https://source.android.com/docs/security/bulletin) list the flaws Google fixes in Android each month. Counted on 14 December 2026 from the 48 bulletin pages of January 2023 to December 2026, taking the rows whose reference points to Android's Bluetooth code (`platform/packages/modules/Bluetooth`): **48 fixes rated Critical or High apply to Android 14**, of which 11 remote code execution, 21 elevation of privilege, 15 information disclosure and 1 denial of service. Remote code execution over Bluetooth means data sent by a device within radio range can run code on the TV, if the TV lacks the fix. Only the bulletin pages were used: summaries on other vulnerability sites list Bluetooth CVE numbers that no bulletin has (CVE-2026-55330, said to be in October 2026) or give another rating and other Android versions (CVE-2026-58835: in the bulletin, Critical elevation of privilege for Android 16 and later only).

The 11 remote code execution fixes for Android 14:

| Bulletin | CVE | Rating | What the bulletin says of that month's most severe flaw |
| --- | --- | --- | --- |
| [2023-12](https://source.android.com/docs/security/bulletin/2023-12-01) | CVE-2023-40088 | Critical | the only Critical remote code execution of the month: "remote (proximal/adjacent) code execution ... User interaction is not needed for exploitation" |
| [2024-02](https://source.android.com/docs/security/bulletin/2024-02-01) | CVE-2024-0031 | Critical | |
| [2024-03](https://source.android.com/docs/security/bulletin/2024-03-01) | CVE-2024-0039 | Critical | |
| [2025-01](https://source.android.com/docs/security/bulletin/2025-01-01) | CVE-2024-43096, CVE-2024-43770, CVE-2024-43771, CVE-2024-49747, CVE-2024-49748 | Critical | all five Critical remote code execution fixes of the month are Bluetooth: "remote (proximal/adjacent) code execution" |
| [2025-03](https://source.android.com/docs/security/bulletin/2025-03-01) | CVE-2025-0084 | Critical | |
| [2025-11](https://source.android.com/docs/security/bulletin/2025-11-01) | CVE-2025-48593 | Critical | the only Critical remote code execution of the month: "User interaction is not needed for exploitation" |
| [2026-06](https://source.android.com/docs/security/bulletin/2026/2026-06-01) | CVE-2026-0059 | High | |

A TV gets these fixes only when its maker ships a system update with a newer security patch. The tested TV has the patch of 2025-07, so it **lacks the last two**: CVE-2025-48593 (Critical, no user interaction needed) and CVE-2026-0059. Meanwhile that preinstalled app turns Bluetooth on again after the TV restarts. The Known flaws panel of the remote counts both among the fixes the TV does not have, under the Bluetooth way in, and marks that way OPEN while Bluetooth is on.

## What the remote does, and what is left

- With Bluetooth kept off (3.0.2 or later), the remote asks the TV every 5 seconds and sets Bluetooth off again at once; after a TV restart, as soon as the TV answers adb. Each time it writes why in `tv-changes.log`.
- Left open: from the moment the TV starts until it answers adb (under a minute twice, 71 minutes once), and the whole time the remote is not running. On a Raspberry Pi the remote starts with the Pi: keep the Pi on.
- If the TV's own remote needs Bluetooth for some keys, keeping Bluetooth off stops those keys. The phone remote does not use Bluetooth.

## How to repeat

As the user that runs the remote (on the Pi, the user in `/etc/init.d/tv-remote`; root has no adb link to the TV), with `adb -s <TV> shell`:

```
dumpsys bluetooth_manager | grep -A3 -i "enable log"
dumpsys package com.mediatek.tv.factory | grep -e userId= -e sharedUser -e pkgFlags -e BLUETOOTH
appops get com.mediatek.tv.factory | grep -i bluetooth
pm set-user-restriction --user 0 no_bluetooth 1
```

Without the filter, `dumpsys bluetooth_manager` also prints the radio's own address: do not share its whole output. The last one changes the TV if it is accepted; `pm set-user-restriction --user 0 no_bluetooth 0` takes it back. On the tested TV it was refused.
