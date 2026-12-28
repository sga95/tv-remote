<sub>[SGA SecRemote](../README.md) / [Docs](README.md) / Will it work for me?</sub>

# Will it work for me?

Your computer, your TV, your network: find your row.

| | |
| --- | --- |
| ✅ | Works. Tested. |
| 🟡 | Should work. Reasoned from how networks work, not tested on a real setup. |
| ❌ | Not supported. The reason and what to do are in the table. |

| Your setup | | In one line |
| --- | :---: | --- |
| Windows computer on Wi-Fi, phone and TV on the same Wi-Fi | ✅ | The usual case. Tested on Windows 11. |
| Raspberry Pi on Wi-Fi, always on | ✅ | Tested on a Pi 5 with Alpine Linux. |
| Mac (macOS) that stays on | 🟡 | Same Python code, Mac steps written (see [Running on a Mac](computers.md#running-on-a-mac)). Not yet tried on a real Mac. |
| Linux computer (Ubuntu, Debian, Fedora and similar) | 🟡 | Same steps as the Pi with the system's own packages (see [Running on Linux](computers.md#running-on-linux)). |
| Computer on a network cable to the same router | 🟡 | Same network, so it should work. The address changes: new certificate, pair the phone again. |
| Computer behind a powerline adapter, in another room | 🟡 | Works like a cable. Check the Windows network profile (Private, not Public). |
| Mesh Wi-Fi, or an extender that keeps one network | 🟡 | One network, so it should work. |
| TV on a cable, phone on Wi-Fi | ✅ | The first LG was used this way, on 2026-12-24: its Wi-Fi did not hold. On an Android TV it should be the same, not tested. |
| Philips Android TV | ✅ | Tested (Android 14). |
| Other Android TV or Google TV (Sony, TCL, Xiaomi, Hisense Google TV, Shield, Chromecast with Google TV) | 🟡 | Expected to work, not yet tested. They need network debugging (adb). |
| Another LG with webOS | 🟡 | Expected to work, not yet tested. Older sets may answer only without encryption. |
| A second router with its own network between phone and computer | ❌ | They cannot reach each other. Set the second router to bridge or access point mode. |
| Phone on a guest Wi-Fi, or "client isolation" switched on | ❌ | Devices cannot see each other. Use the main Wi-Fi or switch isolation off. |
| Phone on mobile data, away from home | ❌ | On purpose: the remote never goes through the internet. |
| A VPN on the phone or the computer that sends all traffic | ❌ | It hides the home network. Switch it off, or allow the local network in it. |
| An IPv6-only network | ❌ | The remote uses IPv4 only. Nearly all home networks still have it. |
| More than one TV with one copy of the remote | ❌ | One TV per copy. |
| LG (webOS), from release 3.3.0: [how to start](lg-webos.md) | ✅ | Tested by hand on one LG of 2016 (webOS 3.4.3): keys, apps, volume, typing. The privacy and security panels are there but off: work in progress. |
| Samsung (Tizen), Roku, Hisense VIDAA | ❌ | They have neither adb nor LG's service, the two ways this remote talks to a TV. |

TV brands in detail: [Which TVs](#which-tvs). Each setup is drawn below. Not sure? Before downloading the remote, run `precheck.py` ([Step 3](install.md#step-3-check-that-it-will-work-here-then-download-the-remote-and-check-it-is-the-real-one)): it looks at this computer, the network and the TVs, changes nothing, and says READY or what is missing. After the setup, `python setup.py --check` tells you what is wrong on your side.

## Which TVs

| | |
| --- | --- |
| **Tested on** | Philips Android TV (Android 14). LG of 2016 (webOS 3.4.3), by hand. |
| **Tried on virtual TVs** | Google's own Android TV and Google TV systems, Android 12, 13, 14 and 16, on an emulator: every switch pressed, what the TV did read back. Results and how to do it yourself: [docs/virtual-tvs.md](virtual-tvs.md). An emulator has no maker's parts: no picture and sound settings, tuner or HDMI inputs. |
| **Expected to work, not yet tested** | Other TVs and boxes that run Android TV or Google TV and offer network debugging (adb): Sony, TCL, Xiaomi, Hisense models with Google TV, Chromecast with Google TV, Nvidia Shield and similar. |
| **Not supported** | Samsung (Tizen), Roku and Hisense VIDAA. They have neither adb nor LG's service. Each would need its own way in; that is not built and not promised. |

The remote does not keep a list of brands. When the page opens it asks the TV what it is and what it has, shows it at the top of the settings ("Connected to: ...") and offers only what that TV can do: buttons for the apps that are installed, the sound presets only where their settings exist, the microphone and camera blocks only from Android 12 on. What a TV lacks is hidden or greyed out with the reason. If the TV does not answer, nothing is hidden.

**Yours is not here?** [Test your TV](agents/test-your-tv.md), also with an AI next to you: it begins by only looking, and it is how a brand moves from "expected" to "tested". The most wanted ones are in [Contributing](../CONTRIBUTING.md).

## Home setups, drawn

Phone and TV are always on your home network. What changes is where the computer sits.

<p align="center">
<img src="setups/pc-wifi.svg" width="360" alt="Computer on Wi-Fi: works, tested">
<img src="setups/raspberry-pi.svg" width="360" alt="Raspberry Pi on Wi-Fi: works, tested">
<img src="setups/pc-cable.svg" width="360" alt="Computer on a network cable: should work, not tested">
<img src="setups/pc-powerline.svg" width="360" alt="Computer behind a powerline adapter: should work, not tested">
<img src="setups/second-router.svg" width="360" alt="A second router with its own network: not supported">
<img src="setups/guest-wifi.svg" width="360" alt="Guest Wi-Fi or client isolation: not supported">
<img src="setups/away.svg" width="360" alt="Phone away from home: not supported">
</p>

On a phone the pictures stack one under the other; on a wide screen they sit side by side.
