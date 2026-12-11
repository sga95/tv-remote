# Raspberry Pi: step by step

One command at a time, to understand each piece and see which part of the code does the work. The same result as [All in one](pi-all-in-one.md) and [Guided](pi-guided.md). Read the prompt and the rules in [README.md](README.md) first.

Each step has up to four parts:

- **Run**: one command. It is idempotent: it checks first, changes only what is missing, and says `OK`, `CHANGED` or `PROBLEM`.
- **Expect**: what the output must show.
- **In the code**: what the program does at this point, in plain words.
- **Read it**: a read-only command that shows that part of the code, so you can follow along.

Commands marked `# root` run as root (`su -`). The others run as `<USER>` in a second SSH session (`ssh <USER>@<PI_IP>`).

## Part A. Tools and files

### S1. The tools

Run:

```sh
for p in python3 android-tools openssl; do apk info -e $p >/dev/null 2>&1 && echo "OK $p" || { apk add -q $p && echo "CHANGED $p installed"; }; done   # root
```

Expect: three lines, `OK` or `CHANGED`.

In the code: `remote_fast.py` and `setup.py` import only Python's standard library; the test checks that for every `.py` file. `adb` is the only outside program the remote starts to talk to the TV.

Read it (as `<USER>`, after S4):

```sh
cd ~/tv-remote && grep -n "^import\|^from" remote_fast.py setup.py
```

### S2. The latest release and its fingerprint

Run (reads only):

```sh
wget -qO- https://api.github.com/repos/sga95/tv-remote/releases/latest | grep -oE '"tag_name": *"v[0-9.]+"|"name": *"tv-remote-[0-9.]+\.zip"|"digest": *"sha256:[0-9a-f]{64}"'
```

Expect: `"tag_name": "v<version>"`, then `"name": "tv-remote-<version>.zip"` and right after it `"digest": "sha256:<64 hex>"` (other files of the release have their own name and digest lines: take the one after the zip). Note the version and those 64 hex characters: they are the zip's SHA-256. The release page shows the same value twice: under `tv-remote-<version>.zip` in "Check the files", and in the small last line `tv-remote-<version>.zip · SHA-256: ... · <size> bytes`. The other hash in that list is `precheck.py`'s.

In the code: the release workflow (`.github/workflows/release.yml`) builds the zip with `make_package.py`, which gives the same bytes for the same files (fixed dates and order), so the SHA-256 on the page is the fingerprint of the one true file.

### S3. Download, check, unpack

Run (root; replace `<version>` and `<sha256>` with the values of S2):

```sh
V=<version>; W=<sha256>; T=$(mktemp -d); chmod 755 $T; Z=$T/tv-remote-$V.zip; wget -qO $Z.part https://github.com/sga95/tv-remote/releases/download/v$V/tv-remote-$V.zip && [ "$(sha256sum $Z.part | cut -d' ' -f1)" = "$W" ] && mv $Z.part $Z && echo "CHANGED downloaded, SHA-256 matches" || echo "PROBLEM SHA-256 differs or download failed: STOP"; [ -f $Z ] && unzip -oq $Z -d $T && ls $T/tv-remote-$V
```

Expect: `CHANGED`, then the file list with `remote_fast.py` and `SHA256SUMS`. `PROBLEM`: stop here.

It downloads as root into a new folder in `/tmp` (memory, not saved) that only root can write (`mktemp -d`): nobody else on the Pi can put a file there first. With the optional outbound rule loaded, the remote's own user cannot reach the internet, which is why root downloads. Run S3 again from the start if you log out before S4: the folder is in `$T` of this root shell only.

### S4. Copy only what differs

Run (root; replace `<USER>` and `<version>`):

```sh
U=<USER>; D=/home/$U/tv-remote; S=$T/tv-remote-<version>; GOOD=yes; [ -n "$T" ] && [ -f $S/SHA256SUMS ] || { echo "PROBLEM no checked download here: run S3 first. STOP"; GOOD=no; }; [ $GOOD = yes ] && while read -r h n; do n=${n#\*}; [ "$(sha256sum "$S/$n" | cut -d' ' -f1)" = "$h" ] || { echo "PROBLEM $n does not match SHA256SUMS: STOP, nothing copied"; GOOD=no; }; done < $S/SHA256SUMS; [ $GOOD = yes ] && { chmod -R a+rX $S; [ -d $D ] || { su -s /bin/sh $U -c "mkdir -p $D" && echo "CHANGED $D created"; }; while read -r h n; do n=${n#\*}; cmp -s "$S/$n" "$D/$n" 2>/dev/null && echo "OK $n" || { su -s /bin/sh $U -c "mkdir -p \"\$(dirname $D/$n)\" && cp $S/$n $D/$n" && echo "CHANGED $n"; }; done < $S/SHA256SUMS; rm -rf $T; }
```

Expect: one line per file. Every file is checked before the first one is copied: one `PROBLEM` line and nothing is copied. At the end the temporary folder is deleted, so a second run starts again from S3 and then prints only `OK`. Settings and secrets are not in the zip and are never touched.

In the code: `make_package.py` writes `SHA256SUMS` (one hash per file). `setup.py` runs the same check in its first step, `step_verify`, when `SHA256SUMS` sits next to it (an unpacked zip on a computer); in the user's folder on the Pi only the listed files are copied, so there it says `skipped`.

Read it:

```sh
cd ~/tv-remote && sed -n '/^def step_verify/,/^def step_adb/p' setup.py
```

## Part B. The TV

### S5. Debugging on the TV

HUMAN: on the TV, Settings, About, OK on **Build** 7 times; Developer options; **USB debugging** and **Network debugging** on. Read the TV's IP address in Settings, Network.

### S6. Tell the remote where the TV is

Run (as `<USER>`):

```sh
cd ~/tv-remote && { [ -s tv.txt ] && echo "OK tv.txt is $(cat tv.txt) (kept)" || { echo <TV_IP>:5555 > tv.txt && echo "CHANGED tv.txt set"; }; } && { [ -s adb.txt ] && echo "OK adb.txt is $(cat adb.txt)" || { echo /usr/bin/adb > adb.txt && echo "CHANGED adb.txt set"; }; }
```

Expect: `tv.txt is <TV_IP>:5555`, `adb.txt is /usr/bin/adb`. If `tv.txt` holds another address, it is kept: change it by hand only if the TV really moved.

In the code: section 1, Settings. The remote reads these two files when it starts and stops at once if `tv.txt` is missing. Settings live in files so the code holds nothing personal.

Read it:

```sh
sed -n '/^# =* 1. Settings/,/^PORT/p' ~/tv-remote/remote_fast.py
```

### S7. Connect to the TV

Run (as `<USER>`):

```sh
adb connect "$(cat ~/tv-remote/tv.txt)"; adb devices -l
```

Expect: `connected to <TV_IP>:5555` (or `already connected`), then a line with `device ... model:...`. Repeating it is harmless.

If not: `unauthorized`: HUMAN, accept "Allow debugging?" on the TV with "Always allow", then run S7 again. `failed to connect`: TV in standby or debugging off.

In the code: section 4, Talking to the TV. `adb()` runs adb with a list of arguments, never through a shell. `tv()` keeps one `adb shell` open and writes one fixed line into it per button, which is why a key feels instant; if that shell died (TV restarted) it connects again and retries once. That is also why the first key after a TV restart can be lost.

Read it:

```sh
sed -n '/^def adb(/,/^def vol_get/p' ~/tv-remote/remote_fast.py
```

## Part C. Certificate and secrets

### S8. The guided setup, without questions

Run (as `<USER>`):

```sh
cd ~/tv-remote && python3 setup.py < /dev/null
```

Expect: lines `1.` to `6.`, each with `kept`, `created` or `skipped`, then `all checks passed` and `Done. Next:`. Run it again: everything says `kept`.

In the code: `main()` in `setup.py` runs six steps in order: `step_verify` (files), `step_adb` (finds adb), `step_tv` (keeps `tv.txt` when it exists), `step_cert`, `step_secrets`, `step_test`. None of them overwrites an existing file. `< /dev/null` answers "no" to the only question it could still ask (replace a certificate made for another address).

Read it:

```sh
sed -n '/^def main/,$p' ~/tv-remote/setup.py
```

### S9. Look at the certificate

Run (as `<USER>`, reads only; the certificate is public, the key is not):

```sh
openssl x509 -in ~/tv-remote/cert.pem -noout -subject -ext subjectAltName -enddate; ip -4 -o addr show scope global | awk '{print "this Pi:", $4}'
```

Expect: `IP Address:<PI_IP>`, the same address as `this Pi`, and an end date about one year ahead.

In the code: `step_cert` asks `lan_ip()` which address leads to the TV (a UDP "connect" that sends nothing), then runs `openssl req -x509 ... -addext subjectAltName=IP:<that address>`. The phone's browser checks that address, so the certificate is tied to it. That is why a new Pi address needs a new certificate and a new pairing.

Read it:

```sh
sed -n '/^def lan_ip/,/^def openssl_bin/p;/^def step_cert/,/^def step_secrets/p' ~/tv-remote/setup.py
```

### S10. The secrets exist (without showing them)

Run (as `<USER>`):

```sh
cd ~/tv-remote && for f in token.txt admin.txt key.pem; do [ -s $f ] && echo "OK $f present" || echo "PROBLEM $f missing"; done
```

Expect: three `OK` lines. Never `cat` these files in an agent session.

In the code: section 3, Secrets and pairing. `TOKEN` (plain link) and `ADMIN` (owner link) are the first part of the address. `allowed()` compares both with `hmac.compare_digest` (constant time), always lets the owner secret through, lets the plain secret through only with a paired phone's cookie, and counts wrong secrets: five within five minutes lock that address for five minutes. A third first part is accepted once, by GET only: the pairing ticket of the app link, made for the address that loaded the owner page (`new_ticket`, `take_ticket`).

Read it:

```sh
sed -n '/^# =* 3. Secrets/,/^def app_link/p;/    def allowed/,/    def do_GET/p' ~/tv-remote/remote_fast.py
```

## Part D. Run it

### S11. One manual start, with the links hidden

Run (as `<USER>`; it does nothing if a copy already listens, because two copies cannot share the port):

```sh
cd ~/tv-remote && netstat -ltn | grep -q ":8765 " && echo "OK already running, not starting a second copy" || { timeout 8 python3 remote_fast.py > /dev/null; echo "exit=$? (124 means it was still serving when the 8 seconds ran out: good)"; }
```

Expect: `exit=124`, or `OK already running`. Any other number: it stopped by itself, and the reason is printed above it (for example `tv.txt is missing` or `cert.pem and key.pem are missing`). Normal output goes to `/dev/null` because it holds the two secret links.

In the code: section 8, Start. It connects to the TV once, waits in a loop until the Pi has an address (`lan_ip()`), prints the links, refuses to start without a certificate, binds to that one address on port 8765 (never `0.0.0.0`), and wraps the socket in TLS 1.2 or newer. `allow_reuse_address = False` keeps a second copy from sharing the port.

Read it:

```sh
sed -n '/^# =* 8. Start/,$p' ~/tv-remote/remote_fast.py
```

### S12. The service file

Run (root; replace `<USER>` at the start). It writes the file only if it is not there:

```sh
U=<USER>; [ -f /etc/init.d/tv-remote ] && echo "OK /etc/init.d/tv-remote exists, kept (compare it with pi-guided.md, G5)" || { printf '%s\n' '#!/sbin/openrc-run' 'name="tv-remote"' 'description="Local TV remote (HTTPS, port 8765)"' 'supervisor="supervise-daemon"' 'command="/usr/bin/python3"' 'command_args="remote_fast.py"' "command_user=\"$U:$U\"" "directory=\"/home/$U/tv-remote\"" 'output_log="/dev/null"' 'error_log="/var/log/tv-remote.err"' 'respawn_delay=5' 'respawn_max=0' "export HOME=/home/$U" '' 'depend() {' '    need net' '    after firewall nftables' '}' '' 'start_pre() {' "    checkpath --file --owner $U:$U --mode 0600 /var/log/tv-remote.err" '}' > /etc/init.d/tv-remote && chmod 755 /etc/init.d/tv-remote && echo "CHANGED service file written"; }; cat /etc/init.d/tv-remote
```

Expect: the file shown, with your user in `command_user`, `directory`, `HOME` and `checkpath`.

What each line does: `supervise-daemon` watches the process and starts it again `respawn_delay=5` seconds after it stops, with no limit (`respawn_max=0`). `need net` waits for the network. `output_log="/dev/null"` throws away the start-up lines with the secret links. `HOME` lets adb find the user's key in `~/.android`.

Systemd instead (not tested): the unit is in [All in one](pi-all-in-one.md).

### S13. Start at boot, and start now

Run (root):

```sh
rc-update show default | grep -qw tv-remote && echo "OK in the default runlevel" || { rc-update add tv-remote default && echo "CHANGED added to the default runlevel"; }; rc-service tv-remote status >/dev/null 2>&1 && echo "OK already running" || { rc-service tv-remote start && echo "CHANGED started"; }
```

Expect: two `OK` or `CHANGED` lines. Restart by hand (`rc-service tv-remote restart`) only after you changed a program file, `tv.txt` or the certificate.

### S14. It listens, on the right address

Run (reads only):

```sh
netstat -ltn | grep ":8765 " || echo "PROBLEM nothing on 8765"
```

Expect: `tcp ... <PI_IP>:8765 0.0.0.0:* LISTEN`. The local address is the Pi's own, not `0.0.0.0`: the remote answers only on the home network card.

### S15. TLS answers

Run (reads only; a handshake sends no request, so it never counts as a wrong secret):

```sh
echo | openssl s_client -connect <PI_IP>:8765 2>/dev/null | grep -E "CONNECTED|subject=|Protocol"
```

Expect: `CONNECTED`, `subject=CN = tv-remote`. Do not test with `curl https://<PI_IP>:8765/<anything>`: a wrong path counts towards the lockout.

### S16. The error log

Run (root):

```sh
tail -n 20 /var/log/tv-remote.err; echo "(end of errors)"
```

Expect: nothing, or only old lines. The file holds error messages only, never the links.

## Part E. Phone, saving, address

### S17. Pair the phone

HUMAN: the owner runs `cat ~/tv-remote/admin.txt` in their own terminal, opens `https://<PI_IP>:8765/<those words>` on the phone (home Wi-Fi, not guest), accepts the certificate warning, bookmarks it, presses Volume +.

In the code: opening the owner link makes `do_GET` send a random 256-bit cookie (`Secure`, `HttpOnly`, `SameSite=Strict`, 90 days); `save_devs()` writes only its SHA-256 to `device.txt`, the newest ten at most.

Read it:

```sh
sed -n '/^def save_devs/,/^FAILS/p;/    def do_GET/,/    def do_POST/p' ~/tv-remote/remote_fast.py
```

### S18. Full health check

Run (as `<USER>`, changes nothing):

```sh
cd ~/tv-remote && python3 setup.py --check; echo "exit=$?"
```

Expect: all `OK`, `All good.`, `exit=0`.

Read it:

```sh
sed -n '/^def check/,/^def main/p' ~/tv-remote/setup.py
```

### S19. Save for the next boot (diskless Alpine only)

Run (root), one line at a time, replacing `<USER>`:

```sh
command -v lbu >/dev/null && echo "diskless: continue" || echo "OK not diskless: skip S19"
grep -qx "+home/<USER>" /etc/apk/protected_paths.d/lbu.list 2>/dev/null && echo "OK home saved" || { mkdir -p /etc/apk/protected_paths.d && echo "+home/<USER>" >> /etc/apk/protected_paths.d/lbu.list && echo "CHANGED home added"; }
lbu include -l | grep -q etc/init.d/tv-remote && echo "OK service file saved" || { lbu include /etc/init.d/tv-remote && echo "CHANGED service file added"; }
[ -z "$(lbu status)" ] && echo "OK nothing unsaved" || { lbu status; lbu commit -d && echo "CHANGED committed"; }
```

Expect: on a second run, four `OK` lines.

### S20. Fixed address

Run (reads only), and give the result to the owner:

```sh
for i in wlan0 eth0; do A=$(ip -4 -o addr show $i 2>/dev/null | awk '{print $4}'); [ -n "$A" ] && echo "$i address $A MAC $(cat /sys/class/net/$i/address)"; done
```

HUMAN: reserve that address for that MAC in the router (DHCP reservation). A static address set on the Pi itself is in [Guided](pi-guided.md), G7, marked not tested.

## Part F. After a router or Pi restart

Run these one by one (all read only). Stop at the first line that is not as expected; the fix is next to it.

| # | Run | Expect | If not |
| --- | --- | --- | --- |
| R1 | `ping -c 3 <PI_IP>` (from another device at home) | replies | Pi off, Wi-Fi not back, or new address: HUMAN, check the router's device list |
| R2 | `ip route \| grep default` | `default via <GATEWAY>` | root: `rc-service wpa_supplicant restart`, then `rc-service networking restart` |
| R3 | `ip -4 -o addr show scope global` | `<PI_IP>`, same as S9 | the router gave a new address: [Guided](pi-guided.md), G8 case B |
| R4 | `rc-update show default \| grep tv-remote` | `tv-remote \| default` | root: S13, then S19 |
| R5 | `rc-service tv-remote status` | `status: started` | root: `rc-service tv-remote start`, then S16 |
| R6 | `netstat -ltn \| grep ":8765 "` | `<PI_IP>:8765 ... LISTEN` | S16 says why |
| R7 | `echo \| openssl s_client -connect <PI_IP>:8765 2>/dev/null \| grep CONNECTED` | `CONNECTED` | S16 |
| R8 | `lbu status` (root, diskless) | nothing | something was not saved: repair it, then `lbu commit -d` |
| R9 | `python3 ~/tv-remote/setup.py --check` (as `<USER>`) | `All good.` | do what its first `PROBLEM` line says |

All good and the phone still fails: the phone is on a guest Wi-Fi or a VPN, or the firewall has no accept rule for 8765 (`nft list ruleset | grep 8765`).
