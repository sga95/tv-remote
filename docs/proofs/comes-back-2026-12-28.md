# What comes back by itself: Bluetooth, a microphone, and what the bulletins say

Public version: no address, serial or name of a device, only Android package names and public CVE numbers. Asked by the owner on 28 December 2026: put in writing that Bluetooth and the microphone come back on, count how many flaws pass from there, and look for who had already found it.

## Bluetooth

On the tested TV (Android 14, MediaTek chip, patch 2025-07) Bluetooth turned off was on again on twelve nights out of twenty-three, 6 to 28 December 2026, each time after a restart nobody asked for. The TV's own log names `com.mediatek.tv.factory`, seven times out of the seven it was asked. The name does not say who decided it: on 30 December 2026 MediaTek's product security team wrote that the behaviour is implemented by the maker of the TV, not by MediaTek. The full record, with every line, what was tried and what the log cannot say, is in [Bluetooth: who turns it on again](bluetooth-2026-12-14.md). On the six virtual TVs, which carry no maker's parts, Bluetooth turned off stays off, also after a restart.

## The microphone

Until release 3.5.0 "Revoke all permissions" sent `pm revoke` alone and looked at the list right after. On 28 December 2026 the virtual TVs were asked again after another app had been turned off and on (Cast, with this remote's own switch):

| Virtual TV | `pm revoke` alone | with `pm set-permission-flags ... user-set` |
| --- | --- | --- |
| Android TV 12 | back | back: `Unknown command: set-permission-flags` |
| Android TV 13 | back | stays revoked |
| Android TV 14 | back | stays revoked |
| Google TV 14 | back | stays revoked |
| Android TV 16 | back | stays revoked |
| Google TV 16 | back | stays revoked |

- **What came back:** the microphone permission of `com.google.android.tts`, Google's speech app. No other app got one back, and no camera.
- **Why.** `dumpsys package` marks that permission `GRANTED_BY_ROLE`: Android gives it for the role the app has. When an app is turned on or off Android looks at the roles again and gives back what is missing, unless the flag `USER_SET` says that a person took it away. `pm revoke` does not set that flag. That is how it reads from outside, from the flags before and after; Android's code was not read.
- **Whose fault.** This remote's: the button said done after looking only once. From 3.5.1 it sets the flag, and the check on the virtual TVs turns another app off and on before it looks.
- **Not affected:** the microphone block of the Privacy panel (`cmd sensor_privacy`), which is one switch for every app. On the virtual TVs it stays on through a restart.
- **On the tested TV**, read on 28 December 2026: the same permission of the same app is `GRANTED_BY_ROLE` too, and it is off with `USER_SET`. So the role is the same as on the virtual TVs, and the revoke holds there today. Whether it ever came back on that TV was not seen.
- **Not tried:** the same turn off and on of another app on a real TV; the permission taken away from the TV's own menu; whether any app used the microphone it got back.

## How many flaws pass from there

The starting sentence was that most Android flaws are in Bluetooth and the microphone. Counted on 28 December 2026 from the 48 [Android Security Bulletins](https://source.android.com/docs/security/bulletin) of January 2023 to December 2026, it is not so for all of them, and it is so for the ones that matter most from a distance. Fixes in Android itself, rated High or Critical, by the code their public link points to:

| Code | All fixes | Remote code execution | of those, Critical |
| --- | --- | --- | --- |
| **Bluetooth** | 90 (9%) | **30 (52%)** | **28 (62%)** |
| videos, sounds, pictures, fonts | 92 | 17 | 9 |
| NFC | 34 | 4 | 4 |
| Wi-Fi | 24 | 2 | 1 |
| network debugging | 2 | 2 | 2 |
| the rest of Android | 696 | 1 | 0 |
| no public link | 37 | 2 | 1 |
| **Total** | **975** | **58** | **45** |

- **The microphone is not a way in.** The word does not appear in the text of the 48 pages. The bulletins do not say what each flaw gives access to, so this does not prove that none reaches it.
- **Left out:** the fixes of chip makers and of the kernel, which depend on the hardware.
- **The tested TV** lacks two of the thirty: CVE-2025-48593 (Critical, "User interaction is not needed for exploitation") and CVE-2026-0059.
- **336 came out after the tested TV's last patch.** Of the fixes that name Android 14, those in the bulletins of August 2025 to December 2026: 40 Critical, 296 High, 15 for remote code execution. Some can reach the TV with Google Play system updates, so this is not the number of holes it has. From the folder of the remote:

  ```bash
  python3 -c "import json; b = json.load(open('cve_data.json'))['bulletins']; f = [x for m in b if m > '2025-07' for x in b[m] if '14' in x[4].split(',')]; print(len(f), sum(x[3] == 'Critical' for x in f), sum(x[2] == 'RCE' for x in f))"
  ```

- **975, not 977:** the bulletins of September and November 2026, last updated on 22 December, no longer list two fixes that were there (CVE-2026-28607 and CVE-2026-28645). `cve_data.json` follows.

## How many TVs carry the same app

Asked by the owner on 28 December 2026. Clean Your TV lets its users publish what is installed on their TV; the counts are of its public tracker, read that day.

| Search | Reports |
| --- | --- |
| [`com.android.bluetooth`](https://github.com/udhaykumarbala/cleanyourtv-app/issues?q=is%3Aissue+%22com.android.bluetooth%22), that is, the reports that list the apps | 13,896 |
| [the same, with `com.mediatek.tv.factory` too](https://github.com/udhaykumarbala/cleanyourtv-app/issues?q=is%3Aissue+%22com.mediatek.tv.factory%22+%22com.android.bluetooth%22) | 792, 5.7% |

- **Carrying the app is not doing the same.** It was seen turning Bluetooth on in one TV only, the tested one. No report on that tracker was found that says it.
- **Many makers:** 27 names in a sample of 200 reports, among them Sharp, Haier, Xiaomi, OnePlus, Philips, Toshiba, Panasonic and Grundig.
- **The search is exact enough:** 40 of those 200 reports, drawn at random, were opened one by one, and the exact name was in all 40.
- **Repeats:** in the same sample 50 reports of 200 have the title of the one next to them. Without them the share is about 4.3%.
- **How many in the world:** Google counts [more than 300 million devices](https://android-developers.googleblog.com/2026/05/increase-google-tv-app-discovery.html) a month with Google TV or Android TV (May 2026). At 4.3% to 5.7% that is 13 to 17 million. **An order of magnitude, not a measurement:** whoever sends those reports is not a sample of the world.

## Who had already written it

Read on 28 December 2026:

- [EFF, 4 October 2017](https://www.eff.org/deeplinks/2017/10/ios-11s-misleading-ish-setting-bluetooth-and-wi-fi-bad-user-security): on iOS 11, Wi-Fi and Bluetooth turned off in the Control Center "will turn back on at 5:00 AM"; bad for user security.
- [ComputerBase, 19 June 2022](https://www.computerbase.de/forum/threads/2020er-philips-tv-bluetooth-ab-werk-aktiv-wie-abschalten.2090163/) (in German): another Philips, 65PUS8505, can be found over Bluetooth even in standby, with no option in its menu to turn it off, also after a factory reset.
- [José Miguel Moreno, 28 January 2024](https://dev.to/josemmo/how-to-disable-bluetooth-on-android-tv-1k6m): on Android TV Bluetooth is always discoverable "with no option to turn it off", and `svc bluetooth disable` turns it off.
- [9to5Google, 15 May 2024](https://9to5google.com/2024/05/15/android-15-beta-2-bluetooth/): in the second beta of Android 15, Bluetooth turned off comes back on the next morning by default.
- [WhisperPair](https://whisperpair.eu/), reported to Google in August 2025 (CVE-2025-36911): Bluetooth headphones taken over in a median of 10 seconds, up to 14 metres, and their microphone used to record. Headphones, not TVs.
- [TechnoDudeX, 25 October 2026](https://github.com/Gathin23/cleanyourtv/pull/1708), a change proposed to the guide of Clean Your TV: from the code of Android 11, `pm revoke` "changes no flags", so the grants that Android runs again after a firmware update can undo it. Not merged: "nobody has seen the grant come back yet". Here it was seen, by another road: the role, and with no update. **They wrote the reason, the missing flag, two months before this page.**

Not found, on 14 and 28 December, in English, and with a few searches in Italian, German and Russian: the app that turns Bluetooth on named from a TV's own log, and the count of the restarts. Not found does not mean that nobody wrote it.

## How to repeat the count

Save the 48 pages as `2023-01.html` to `2026-12.html`, then `python3 ways.py 20*.html`:

```python
import collections, html, re, sys
WAYS = [("Bluetooth", r"packages/modules/Bluetooth|system/bt|apps/Bluetooth"), ("NFC", r"[Nn]fc"), ("Wi-Fi", r"modules/Wifi|wpa_supplicant"),
        ("network debugging", r"modules/adb"),
        ("videos, sounds, pictures, fonts", r"frameworks/av|external/(lib|aac|giflib|dng_sdk|freetype|skia|rust/crabbyavif)|hardware/interfaces/media")]
clean = lambda cell: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", cell))).strip()
fixes = {}
for name in sys.argv[1:]:                                    # the 48 saved pages, 2023-01.html to 2026-12.html
    for table in re.findall(r"<table.*?</table>", open(name, encoding="utf-8").read(), re.S):
        rows = [re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S) for row in re.findall(r"<tr[^>]*>(.*?)</tr>", table, re.S)]
        if rows and rows[0] and clean(rows[0][-1]) == "Updated AOSP versions":
            for row in rows[1:]:
                if len(row) == 5 and clean(row[3]) in ("Critical", "High"):
                    code = " ".join(re.findall(r'googlesource\.com/([^"]+?)/?\+', row[1])) or None
                    way = next((w for w, where in WAYS if code and re.search(where, code)), "the rest of Android" if code else "no public link")
                    for cve in re.findall(r"CVE-\d{4}-\d+", clean(row[0])):
                        fixes[name, cve] = way, clean(row[2]), clean(row[3])
for title, keep in (("all", lambda f: True), ("remote code execution", lambda f: f[1] == "RCE"), ("of those, Critical", lambda f: f[1:] == ("RCE", "Critical"))):
    count = collections.Counter(f[0] for f in fixes.values() if keep(f))
    print(title, sum(count.values()), count.most_common())
```
