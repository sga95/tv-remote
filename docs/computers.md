<sub>[SGA SecRemote](../README.md) / [Docs](README.md) / Mac, Linux, Windows, Raspberry Pi</sub>

# Mac, Linux, Windows, Raspberry Pi

The same remote on each computer, how to start it by itself, and how to unpair a phone.

## Setup by hand

Put the TV address in `tv.txt` (and the adb path in `adb.txt` if adb is not on PATH), create `cert.pem` and `key.pem` for the computer's LAN address with OpenSSL (on Windows `python setup.py` makes them without it), then run `python remote_fast.py`. The secrets are created on first start and kept in `token.txt` and `admin.txt`.

In between: `python setup.py --manual` asks for the TV address instead of looking for it, does each step with you and starts nothing by itself. At the end start the remote yourself, then pair the phone with `python setup.py --pair` or by typing the owner link from `admin.txt`.

## Running on a Mac

*The same steps with Mac commands; not yet tried on a real Mac.*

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

## Running on Linux

*Ubuntu, Debian, Fedora and similar computers.*

The same steps as on Windows, with the system's own packages. Open a terminal.

- **Step 2:** `sudo apt install python3 adb openssl` (Debian, Ubuntu, Raspberry Pi OS) or `sudo dnf install python3 android-tools openssl` (Fedora).
- **Step 3:** check with `sha256sum ~/Downloads/precheck.py`, run `python3 ~/Downloads/precheck.py`, and download the zip only after `READY`.
- **Steps 4 to 7:** `unzip ~/Downloads/tv-remote-<version>.zip -d ~/tv-remote`, go into the folder, then `python3 setup.py`. It ends with the QR code. Another phone later: `python3 setup.py --pair`.
- **Firewall:** if the system blocks incoming connections (ufw), allow the remote's port from the home network only: `sudo ufw allow from <your home network, for example 192.168.1.0/24> to any port 8765 proto tcp`.
- **Start it by itself:** the Raspberry Pi guides in `docs/agents/` set it up as a service (OpenRC, tested; systemd, given and marked not tested). Run the remote as your normal user, never as root.

## Running on Windows

*Autostart, firewall.*

- Autostart: a scheduled task "TV Remote" runs `pythonw.exe remote_fast.py` at logon (restart on failure, no admin rights). `install.cmd` registers it and starts it. Remove it with `Unregister-ScheduledTask -TaskName 'TV Remote' -Confirm:$false`.
- Firewall: with inbound blocked by default, one allow rule is needed: TCP, the remote port, local subnet, the Python program, Private profile (`New-NetFirewallRule`, run once in an administrator PowerShell). Remove it with `Remove-NetFirewallRule`.
- Start waits for the network, so a logon before Wi-Fi is up does not stop it.

## Running on a Raspberry Pi

*Always on, no laptop needed.*

The same procedure as copy-and-paste commands for an AI agent or a terminal, in three versions (all in one, guided, step by step), each with what the output must show: [docs/agents](agents/README.md). Optional: [Telegram alerts](agents/pi-telegram-alerts.md) from the Pi, which also takes commands; `/update remote` brings the remote on the Pi to the latest release from the chat: it takes the scripts of that release's tag, never of `main`, and stops on any hash that does not match. It first answers with the tag and the SHA-256 of what would run, and runs it only when you send back the code it gives; it refuses a release older than the one installed. It trusts GitHub and the release alone: nothing is signed yet. A bot set up before 3.0.0 cannot update itself this way: run Step 2 of that page by hand once.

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

   Check the file with `nft -c -f` before loading it, then press a few keys on the phone. `nft list chain inet filter output` shows the counter: it should stay at zero. Tested result and limits: [docs/proofs/outbound-rule-2026-11-18.md](proofs/outbound-rule-2026-11-18.md).

What differs from Windows:

- The traffic watch of the status panel is Windows only; on the Pi the panel says "not available on this system". The only-adb and no-outside-address checks of `test_remote_fast.py` still run.
- Anyone who holds the SD card can read the saved configuration: the adb key, the TLS key and the secrets. Keep the card physically safe.
- Tested on one Pi only. Packages with compiled parts may not build on Alpine (it uses musl); the remote needs none.
- If it does not come back after a reboot, the usual cause is that something was not saved: the remote's folder, the user's home (with the adb key and the pairing) and the service file must be in the saved paths, then `lbu commit -d`. Never make the admin user without a password on a diskless system, and save the root and user SSH keys before the first reboot, or nobody can log in.
- Wi-Fi that never connects on a headless first boot: many routers now use WPA3. The Wi-Fi file needs `key_mgmt=WPA-PSK SAE` and `ieee80211w=1`, not just `WPA-PSK`. A phone's Wi-Fi details show the security type; Windows hides it without location services.
- The phone shows a certificate error after the Pi gets a new address: reserve the address in the router, then delete `cert.pem` and `key.pem` and run `python3 setup.py` again.
- Give the TV a fixed address in the router too. Following a TV that got a new address (see [When addresses change](troubleshooting.md#when-addresses-change)) asks the whole home network, and the outbound rule above lets the remote talk only to the TV: on the Pi the search would find nothing and every refused attempt would add to the rule's counter. So on a Pi with that rule do not let the setup remember the TV (no `tv_id.txt`): the remote then never searches and stays on the address in `tv.txt`.

## Unpair a device

A device you still have in your hands: delete `device.txt` and restart. Every device is unpaired; open the owner URL on the devices you want to keep; on a phone that uses the app, then tap **Open in the app** on that page.

A **lost or stolen** device: that is not enough. The two secrets do not change, and the device may still hold the owner link (a bookmark, the browser history), which pairs it again at once. Change the secrets too:

1. Stop the remote, delete `device.txt`, `admin.txt` and `token.txt`, and start it again. At start it makes two new secrets (random letters; to get words instead, run `python setup.py` before the start: it creates only the files that are missing) and prints the two new links. Every old link, bookmark and pairing stops working, on every device.
2. Pair each device you keep again: `python setup.py --pair` and its QR code, or the new owner link (`https://<computer address>:8765/<what the new admin.txt holds>`) typed on the device. Bookmark the new page in place of the old one. On a phone that uses the app, then tap **Open in the app** on the owner page: the link gives the app the new plain secret.
3. On a Raspberry Pi with diskless Alpine, run `lbu commit -d` once the remote has started, or the old secrets and pairings come back at the next reboot.

A pairing also ends by itself 90 days after it was made: the server refuses it then, not only the phone's browser. Open the owner link on that device again to pair it for 90 more days.

## The computer is on a cable, in another room, through a powerline adapter

**What is tested and what is reasoned.** This guide was tested on Windows 11 on Wi-Fi and on a Raspberry Pi. The setup below is **reasoned** from how powerline adapters and Windows work: it has not been tested on a real powerline link. Where a step depends on your own equipment, it says so.

A powerline adapter pair carries Ethernet over the electrical wiring. It is a plain cable replacement: the computer stays on the same home network, behind the same router, so the phone and the TV on Wi-Fi reach it as before and the remote needs no change. The only things that change are listed here.

1. **The computer gets a different address.** Wi-Fi and cable are two network cards with two addresses. The certificate and the pairing are tied to the address, exactly as in "changed address" in [the table](troubleshooting.md). After you move to the cable: open PowerShell in the remote's folder, run `python setup.py --check`, then `python setup.py`, answer **Y** to the new certificate, restart the remote, and open the owner link on the phone again. To see the computer's address on the cable run `Get-NetIPAddress -AddressFamily IPv4 | Select InterfaceAlias,IPAddress`.
2. **Same network as the phone and the TV.** The first three numbers of the computer's address, the phone's and the TV's must be the same (for example all `192.168.1.x`). If they differ, something between them is a second router (some powerline adapters with Wi-Fi, or a router in "extender" mode, create their own network). Plug the cable side into the main router's network, or switch that device to "access point" or "bridge" mode.
3. **Windows may call the cable a new network, and set it to Public.** Then the firewall rule for the Private profile does not apply and the phone cannot connect. Check with `Get-NetConnectionProfile` (the line `NetworkCategory`). To make it Private, in an administrator PowerShell: `Set-NetConnectionProfile -InterfaceAlias "<the name shown above>" -NetworkCategory Private`. Do this only on your own home network.
4. **Wi-Fi built into the adapter, guest network or client isolation.** If the phone joins the adapter's own Wi-Fi, or a guest network, the router or adapter may stop devices from seeing each other ("AP isolation" or "client isolation"). Put the phone on the main Wi-Fi, or switch the isolation off in the router.
5. **A weak powerline link shows as slow or lost key presses.** Speed depends on the wiring, and on what else shares the circuit. Plug the adapters straight into a wall socket (not into a multi-socket strip or surge protector), keep them off the same socket as a heater, charger or dryer, and try another socket. To measure: in PowerShell run `ping -n 20 <the TV's address>`. Many lost lines, or times that often go above 100 ms, mean the link is the problem.
6. **Reserve the address.** A wired computer in another room is easy to forget; its address can change after a router restart. Reserve it in the router (DHCP reservation), or the certificate and the pairing will break again.
