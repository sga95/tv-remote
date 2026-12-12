# Raspberry Pi: guided

The same work as [All in one](pi-all-in-one.md), cut into nine blocks, G0 to G8. After each block: what just happened, the logs to look at, and what they must show. Read the prompt and the rules in [README.md](README.md) first.

Run everything as root on the Pi (`ssh <USER>@<PI_IP>`, then `su -`). Every block is **idempotent**: it checks first and changes only what is missing, printing `OK` (already right, untouched), `CHANGED` (changed now, exactly this) or `PROBLEM` (not right, left alone on purpose, with what to do). Paste a block twice and the second time it prints only `OK`.

## G0. Your values (paste once per SSH session)

```sh
U=<USER>; TVIP=<TV_IP>
umask 022; H=/home/$U; D=$H/tv-remote; T=$(mktemp -d); chmod 755 "$T"; trap 'rm -rf "$T"' EXIT
as_user() { su -s /bin/sh "$U" -c "export HOME=$H; $1"; }
uline() { as_user "head -n 1 '$1'" 2>/dev/null | cut -c1-64; }
ok() { echo "  OK        $1"; }; changed() { echo "  CHANGED   $1"; }; problem() { echo "  PROBLEM   $1"; }
[ "$(id -u)" = 0 ] && [ "$U" != root ] && id "$U" >/dev/null && ok "root shell, remote user $U, folder $D"
```

**What happens:** nothing on the system but one empty folder. It sets names used by the next blocks: `as_user` runs a command as the remote's user with its own home, so adb finds that user's key in `~/.android`; `uline` reads the first line of one of that user's files as that user, so a link to a file only root may read shows nothing. `T` is a new folder in `/tmp` made by root for this session only (`mktemp -d`): nobody else can put a file in it first. It is deleted when you log out.

**Expect:** `OK root shell, remote user <USER>, folder /home/<USER>/tv-remote`. Nothing printed: you are not root or the user does not exist.

## G1. Tools

```sh
for pkg in python3 android-tools openssl; do
  apk info -e "$pkg" >/dev/null 2>&1 && ok "$pkg installed" || { apk add -q "$pkg" && changed "$pkg installed"; }
done
python3 --version; adb version | head -1; openssl version
```

**What happens:** Alpine's package manager installs Python (runs the remote), android-tools (`adb`, which talks to the TV) and openssl (makes the certificate). The remote needs nothing else: no pip package.

**Logs:** the three version lines.

**Expect:** `Python 3.x`, `Android Debug Bridge version ...`, `OpenSSL ...`. If `apk add` fails: `apk update`, then the block again.

## G2. Program files

```sh
( # in brackets: a STOP ends this block only, never your root shell
[ -d "${T:-}" ] || { problem "no folder T: paste G0 first. STOP"; exit 1; }
J=$(wget -qO- https://api.github.com/repos/sga95/tv-remote/releases/latest) || { problem "cannot read the latest release on GitHub: STOP"; exit 1; }
V=$(echo "$J" | grep -o '"tag_name": *"v[0-9.]*"' | sed 's/.*"v\([0-9.]*\)"/\1/')
WANT=$(echo "$J" | python3 -c 'import json, sys
j = json.load(sys.stdin); z = "tv-remote-%s.zip" % j.get("tag_name", "v")[1:]
d = next((a.get("digest") or "" for a in j.get("assets", []) if a.get("name") == z), "")
print(d[7:] if d.startswith("sha256:") else "")' 2>/dev/null)   # the zip's SHA-256 as GitHub lists it
[ -n "$WANT" ] || WANT=$(echo "$J" | grep -o '[^(]SHA-256: [0-9a-f]\{64\}' | tail -n 1 | sed 's/.*: //')   # else the zip's line in the notes
[ -n "$V" ] && [ -n "$WANT" ] || { problem "no version or no SHA-256 on the release page: STOP"; exit 1; }
Z=$T/tv-remote-$V.zip; S=$T/tv-remote-$V; rm -rf "$Z" "$S"
echo "latest release: $V  published SHA-256: $WANT"
wget -qO "$Z" "https://github.com/sga95/tv-remote/releases/download/v$V/tv-remote-$V.zip" || { problem "download failed: STOP"; exit 1; }
[ "$(sha256sum "$Z" | cut -d' ' -f1)" = "$WANT" ] || { problem "SHA-256 differs: STOP, do not use it (SECURITY.md)"; exit 1; }
ok "downloaded, SHA-256 matches"
unzip -oq "$Z" -d "$T" && [ -f "$S/SHA256SUMS" ] || { problem "unzip failed: STOP"; exit 1; }
while read -r h n; do n=${n#\*}
  [ "$(sha256sum "$S/$n" | cut -d' ' -f1)" = "$h" ] || { problem "$n does not match SHA256SUMS: STOP, nothing copied"; exit 1; }
done < "$S/SHA256SUMS"
ok "every file matches SHA256SUMS"; chmod -R a+rX "$S"
[ -d "$D" ] || { as_user "mkdir -p '$D'"; changed "folder $D created"; }
while read -r h n; do n=${n#\*}
  cmp -s "$S/$n" "$D/$n" 2>/dev/null || { as_user "mkdir -p \"\$(dirname '$D/$n')\" && cp '$S/$n' '$D/$n'" && changed "$n copied (release $V)"; }
done < "$S/SHA256SUMS"
)
ls -l "$D"
```

**What happens:** it asks GitHub for the latest release, downloads its zip into the folder `T` of G0 (in `/tmp`: memory, not saved, gone at the next boot) as root, and compares its SHA-256 with the one published on the release page. It unpacks the zip again on every run, checks every file inside against `SHA256SUMS` (the list `make_package.py` writes into every zip) before it copies any, and then copies into the user's folder only the files that differ from the copy already there. Any mismatch stops the block before a single file is copied. Settings and secrets are not in the zip, so they are never touched.

The download runs as root on purpose: if the optional outbound rule is loaded, the remote's own user cannot reach the internet at all.

**Logs:** the `latest release` line and `ls -l`.

**Expect:** `OK every file matches SHA256SUMS`; first time, one `CHANGED` line per file. Second time, no `CHANGED` line. `ls` shows `remote_fast.py`, `setup.py`, `test_remote_fast.py`, `version.txt`, owned by `<USER>` (`SHA256SUMS` stays in `T`: only the files it lists are copied). A `PROBLEM ... STOP` line: do not go on.

## G3. The TV

HUMAN first, once: on the TV, Settings, About, press OK on **Build** 7 times; Developer options; switch on **USB debugging** and **Network debugging**. Note the TV's IP address (Settings, Network).

```sh
[ -s "$D/tv.txt" ] && { CUR=$(uline "$D/tv.txt"); [ "${CUR%:*}" = "$TVIP" ] && ok "tv.txt is $CUR" || problem "tv.txt says $CUR, not $TVIP: kept, change it by hand only if the TV moved"; } \
  || { as_user "echo '$TVIP:5555' > '$D/tv.txt'"; changed "tv.txt set to $TVIP:5555"; }
[ -s "$D/adb.txt" ] && ok "adb.txt is $(uline "$D/adb.txt")" || { as_user "echo /usr/bin/adb > '$D/adb.txt'"; changed "adb.txt set"; }
TV=$(uline "$D/tv.txt"); ping -c 2 -W 2 "${TV%:*}" >/dev/null && ok "TV answers ping" || problem "TV does not answer ping: wake it"
as_user "adb connect $TV; adb devices -l"
```

**What happens:** `tv.txt` tells the remote where the TV is (address and adb port 5555). `adb connect` opens a debugging connection to the TV; it is harmless to repeat. The first time, the TV does not know this Pi's key: it shows "Allow debugging?" and the connection stays `unauthorized` until someone accepts. The key is in `/home/<USER>/.android/adbkey` (a secret: never print it).

**Logs:** the output of `adb devices -l`.

**Expect:** a line `<TV_IP>:5555  device  product:... model:...`. `unauthorized`: HUMAN, accept on the TV with "Always allow", then paste the last line again. `offline` or `failed to connect`: TV in standby or debugging off.

## G4. Certificate, secrets, self-check

```sh
for f in cert.pem key.pem token.txt admin.txt; do [ -s "$D/$f" ] && echo "before: $f present" || echo "before: $f missing"; done
as_user "cd '$D' && python3 setup.py < /dev/null"
for f in cert.pem key.pem token.txt admin.txt; do [ -s "$D/$f" ] && echo "after:  $f present" || echo "after:  $f missing"; done
openssl x509 -in "$D/cert.pem" -noout -subject -ext subjectAltName -enddate
```

**What happens:** `setup.py` runs its six steps. With `tv.txt` and `adb.txt` written it asks nothing. It makes a self-signed certificate for the Pi's own address (so the phone can use HTTPS), two secrets of nine words each (`token.txt` for the plain link, `admin.txt` for the owner link), then runs `test_remote_fast.py`. It never overwrites a file that exists; `< /dev/null` makes it answer "no" to the only question it could ask (replace a certificate made for another address).

**Logs:** the setup's own lines `1.` to `6.`, the before and after lists, and the certificate's details (public, not secret).

**Expect:** `all checks passed`, the four files present after, `subjectAltName ... IP Address:<PI_IP>`, `notAfter` about one year ahead. If the certificate shows another address, see G8, case B.

## G5. The service

```sh
cat > "$T/tv-remote.initd" <<EOT
#!/sbin/openrc-run
name="tv-remote"
description="Local TV remote (HTTPS, port 8765)"
supervisor="supervise-daemon"
command="/usr/bin/python3"
command_args="remote_fast.py"
command_user="$U:$U"
directory="$D"
output_log="/dev/null"
error_log="/var/log/tv-remote.err"
respawn_delay=5
respawn_max=0
export HOME=$H

depend() {
    need net
    after firewall nftables
}

start_pre() {
    checkpath --file --owner $U:$U --mode 0600 /var/log/tv-remote.err
}
EOT
if [ ! -f /etc/init.d/tv-remote ]; then cp "$T/tv-remote.initd" /etc/init.d/tv-remote && chmod 755 /etc/init.d/tv-remote && changed "service file written"
elif cmp -s "$T/tv-remote.initd" /etc/init.d/tv-remote; then ok "service file as expected"
else problem "service file differs: kept. Compare: diff $T/tv-remote.initd /etc/init.d/tv-remote"; fi
rc-update show default | grep -qw tv-remote && ok "in the default runlevel" || { rc-update add tv-remote default >/dev/null && changed "added to the default runlevel"; }
rc-service tv-remote status >/dev/null 2>&1 && ok "already running (restart by hand only if G2 or G4 changed something: rc-service tv-remote restart)" \
  || { rc-service tv-remote start && changed "started"; }
sleep 3; rc-service tv-remote status; netstat -ltn | grep ":8765 "
echo | openssl s_client -connect "$(openssl x509 -in "$D/cert.pem" -noout -ext subjectAltName | grep -o 'IP Address:[0-9.]*' | cut -d: -f2):8765" 2>/dev/null | grep -E "CONNECTED|subject=|Protocol"
tail -n 20 /var/log/tv-remote.err
```

**What happens:** OpenRC's `supervise-daemon` starts `python3 remote_fast.py` as `<USER>` in the remote's folder, after the network is up (`need net`), and starts it again 5 seconds after any stop, without limit. Normal output goes to `/dev/null` because the remote prints the two secret links when it starts; only errors are kept, in a file only `<USER>` and root can read. The remote itself waits in a loop until the Pi has an address, then binds to that address only, port 8765, with TLS.

**Logs:** `status: started`; the `netstat` line; the TLS handshake (it sends no request, so it never counts as a wrong secret); the error file.

**Expect:** `tcp ... <PI_IP>:8765 ... LISTEN` (the Pi's address, not `0.0.0.0`), `CONNECTED`, `subject=CN = tv-remote` (or `CN=tv-remote`), and an empty error file or only old lines. Error lines and what they mean: `tv.txt is missing`, `cert.pem and key.pem are missing` (back to G3, G4); `Address already in use` (a second copy runs: `ps | grep remote_fast`).

Systemd instead of OpenRC (not tested): use the unit in [All in one](pi-all-in-one.md) and `journalctl -u tv-remote -n 50` as the log.

## G6. Pair the phone, then the full check

HUMAN: the owner runs `cat /home/<USER>/tv-remote/admin.txt` in their own terminal (not the agent), opens `https://<PI_IP>:8765/<those words>` on the phone on the home Wi-Fi, accepts the warning (Advanced, continue), bookmarks it and presses Volume +.

```sh
as_user "cd '$D' && python3 setup.py --check"; echo "exit=$?"
[ -s "$D/device.txt" ] && ok "device.txt present: $(wc -l < "$D/device.txt") paired device(s)" || problem "no paired phone yet"
```

**What happens:** opening the owner link gave the phone a random cookie; the remote keeps only its SHA-256 in `device.txt`. From now on the plain link works on that phone too. The check changes nothing.

**Expect:** every line `OK`, `All good.`, `exit=0`.

## G7. Saving, and a fixed address

**Saving (diskless Alpine only).** Without it the Pi forgets the remote, its secrets, the adb key and the pairing at the next boot.

```sh
if command -v lbu >/dev/null; then
  LL=/etc/apk/protected_paths.d/lbu.list
  grep -qx "+home/$U" "$LL" 2>/dev/null && ok "home/$U is a saved path" || { mkdir -p "${LL%/*}"; echo "+home/$U" >> "$LL"; changed "home/$U added to saved paths"; }
  lbu include -l 2>/dev/null | grep -q etc/init.d/tv-remote && ok "service file is a saved path" || { lbu include /etc/init.d/tv-remote; changed "service file added to saved paths"; }
  echo "unsaved now:"; lbu status
  [ -z "$(lbu status)" ] && ok "nothing to commit" || { lbu commit -d && changed "committed"; }
  echo "unsaved after:"; lbu status
else ok "not diskless: nothing to save"; fi
```

**What happens:** on diskless Alpine the system lives in memory; `lbu commit -d` writes the chosen paths to the SD card and removes older backups. The home folder holds the program, the secrets, the adb key and `device.txt`.

**Expect:** `unsaved after:` followed by nothing.

**Fixed address.** The certificate and the pairing are tied to `<PI_IP>`.

- Recommended: a reservation in the router (HUMAN; the agent cannot open the router page). Give the owner these values:

  ```sh
  for i in wlan0 eth0; do A=$(ip -4 -o addr show "$i" 2>/dev/null | awk '{print $4}'); [ -n "$A" ] && echo "$i  address $A  MAC $(cat /sys/class/net/$i/address)"; done
  ```

- Static address on the Pi (not tested, can cut a headless Pi off the network): only with the owner's yes and a screen and keyboard at hand. Look first with `cat /etc/network/interfaces`, keep a copy with `cp -n /etc/network/interfaces /etc/network/interfaces.bak` (`-n` never overwrites an older copy), then replace the `iface wlan0 inet dhcp` block with `iface wlan0 inet static` and the lines `address <PI_IP>`, `netmask 255.255.255.0`, `gateway <GATEWAY>` (from `ip route`). Choose an address outside the router's DHCP range. `lbu commit -d`, then restart the Pi.

## G8. After a router or Pi restart, the page does not open

Paste G0 again first (new SSH session). Then:

```sh
echo "up for: $(uptime | sed 's/.*up *//; s/,.*//')"
ip -4 -o addr show scope global | awk '{print "my address:", $2, $4}'
ip route | grep default || echo "no default route"
openssl x509 -in "$D/cert.pem" -noout -ext subjectAltName | grep -o 'IP Address:[0-9.]*'
rc-update show default | grep tv-remote || echo "NOT in the default runlevel"
rc-service tv-remote status
netstat -ltn | grep ":8765 " || echo "nothing listens on 8765"
tail -n 10 /var/log/tv-remote.err
command -v lbu >/dev/null && { echo "unsaved:"; lbu status; }
```

This block only reads. Find your case, top first:

| You see | Case | Do, one command at a time, then this block again |
| --- | --- | --- |
| `no default route` | A. Wi-Fi did not come back | `rc-service wpa_supplicant restart` then `rc-service networking restart` |
| `my address` differs from `IP Address` | B. The router gave a new address | HUMAN: reserve the certificate's address for this Pi in the router, restart the Pi. Or, with the owner's yes, make a new certificate: as `<USER>` `cd ~/tv-remote && mv cert.pem cert.pem.old && mv key.pem key.pem.old && python3 setup.py < /dev/null`, then `rc-service tv-remote restart`, then pair the phone again (G6) |
| `NOT in the default runlevel` | C. It never starts at boot | `rc-update add tv-remote default`, then G7 saving |
| `unsaved:` lists files, Pi was restarted | D. Diskless: something was not committed | repair what is missing (G2 to G5), then `lbu commit -d` |
| `status: stopped` or `crashed` | E. Service down | `rc-service tv-remote start`, then read the error file |
| `started` but nothing listens | F. Waiting for the network or crashing | the error file says which; `tv.txt is missing` or `cert.pem ... missing` means case D |
| everything fine here | G. Between phone and Pi | phone on the main Wi-Fi (not guest), VPN off, link exactly `https://<PI_IP>:8765/...`; firewall: `nft list ruleset | grep 8765` must show an accept rule |

For a ready-made report with the fix on each line, use [All in one](pi-all-in-one.md), Block 2.
