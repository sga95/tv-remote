# Raspberry Pi: all in one

Two blocks to copy and paste. Read the prompt and the rules in [README.md](README.md) first. The same work, explained: [Guided](pi-guided.md), [Step by step](pi-step-by-step.md).

Both blocks run **as root on the Pi** (`ssh <USER>@<PI_IP>`, then `su -`). Each block writes a small script to a new file in `/tmp` that only root can write (`mktemp`), runs it and deletes it. Writing it to a file first means a failing command stops the script, never your SSH session.

## How to read the output

Every action prints exactly one line:

| Line | Meaning |
| --- | --- |
| `OK        ...` | Already as it should be. Nothing was touched. |
| `CHANGED   ...` | This run changed exactly this, and nothing else. |
| `PROBLEM   ...` | Not as it should be and not changed on purpose (it would overwrite something of yours). The line says what to do. |
| `STOP      ...` | The script stopped here. Nothing after this line ran. |

The last line is always `RESULT: ...` with the number of changes and problems.

**Idempotent:** run Block 1 a second time and it must end with `RESULT: OK, 0 change(s), 0 problem(s)` (or the same problems as before). If a second run changes something again, that is a fault: stop and report it. Block 2 only reads.

What the scripts never do: overwrite or delete a secret, the certificate, `tv.txt`, `adb.txt`, `device.txt` or an existing service file; print a secret; touch the firewall, the router or the network settings. Where one of those is in the way, you get a `PROBLEM` line and the command to run by hand.

## Block 1. Install or bring up to date

Before: the TV is on, network debugging is on in its developer options, and you know its address ([Step 1](../install.md#step-1-switch-on-debugging-on-the-tv)). Replace `<USER>` and `<TV_IP>` in the last line only.

```sh
F=$(mktemp) && cat > "$F" <<'TV_INSTALL'
#!/bin/sh
# Install or bring up to date the TV remote on Alpine Linux, as an OpenRC service.
# Usage: sh <this file> <USER> <TV_IP>. Idempotent: it changes only what is missing, and says so.
set -u
umask 022   # a stricter umask left in the shell (umask 077 of the token step) would hide the download from the user
U=${1:-}; TVIP=${2:-}; N=0; P=0; RESTART=0
ok()      { echo "  OK        $1"; }
changed() { N=$((N+1)); echo "  CHANGED   $1"; }
problem() { P=$((P+1)); echo "  PROBLEM   $1"; }
stop()    { echo "  STOP      $1"; echo "RESULT: STOPPED, $N change(s) made before stopping, $P problem(s)"; exit 1; }
[ -n "$U" ] && [ -n "$TVIP" ] || stop "usage: sh <this file> <USER> <TV_IP>"
[ "$(id -u)" = 0 ] || stop "run as root (su -)"
[ "$U" != root ] || stop "the remote never runs as root: give a normal user"
id "$U" >/dev/null 2>&1 || stop "user $U does not exist"
echo "$TVIP" | grep -Eq '^(10|172\.(1[6-9]|2[0-9]|3[01])|192\.168)\.[0-9]+\.[0-9]+(\.[0-9]+)?$' || stop "$TVIP is not a home-network address"
H=/home/$U; D=$H/tv-remote
as_user() { su -s /bin/sh "$U" -c "export HOME=$H; $1"; }
# A new folder for this run only, made by root: nobody else can put a file in it first. Deleted at the end.
T=$(mktemp -d) || stop "mktemp failed"; trap 'rm -rf "$T"' EXIT; chmod 755 "$T"   # the user copies from here

echo "1/8 tools"
for pkg in python3 android-tools openssl; do
  if apk info -e "$pkg" >/dev/null 2>&1; then ok "$pkg installed"
  else apk add -q "$pkg" || stop "apk add $pkg failed"; changed "$pkg installed"; fi
done

echo "2/8 program files"
# Downloaded as root into /tmp: the remote's own user may be barred from the internet by the outbound rule.
J=$(wget -qO- https://api.github.com/repos/sga95/tv-remote/releases/latest) || stop "cannot read the latest release on GitHub"
V=$(echo "$J" | grep -o '"tag_name": *"v[0-9.]*"' | sed 's/.*"v\([0-9.]*\)"/\1/')
WANT=$(echo "$J" | python3 -c 'import json, sys
j = json.load(sys.stdin); z = "tv-remote-%s.zip" % j.get("tag_name", "v")[1:]
d = next((a.get("digest") or "" for a in j.get("assets", []) if a.get("name") == z), "")
print(d[7:] if d.startswith("sha256:") else "")' 2>/dev/null)   # the zip's SHA-256 as GitHub lists it
[ -n "$WANT" ] || WANT=$(echo "$J" | grep -o '[^(]SHA-256: [0-9a-f]\{64\}' | tail -n 1 | sed 's/.*: //')   # else the zip's line in the notes
[ -n "$V" ] && [ -n "$WANT" ] || stop "the release page shows no version or no SHA-256"
Z=$T/tv-remote-$V.zip
wget -qO "$Z" "https://github.com/sga95/tv-remote/releases/download/v$V/tv-remote-$V.zip" || stop "download failed"
GOT=$(sha256sum "$Z" | cut -d' ' -f1)
[ "$GOT" = "$WANT" ] || stop "SHA-256 differs (download $GOT, published $WANT). Do not use it, report it (SECURITY.md)"
ok "release $V downloaded (temporary folder), SHA-256 matches the release page"
if [ -e /etc/tv-alerts/release-keys ]; then   # this Pi takes only signed releases: pi-telegram-alerts.md, Step 4
  wget -qO "$Z.sig" "https://github.com/sga95/tv-remote/releases/download/v$V/tv-remote-$V.zip.sig" 2>/dev/null || stop "release $V has no signature yet, or GitHub was not reached"
  SAYS=$(/usr/local/bin/tv-verify "$Z" "$V" 2>&1) && ok "$SAYS" || stop "$SAYS"
fi
S=$T/tv-remote-$V
unzip -oq "$Z" -d "$T" || stop "unzip failed"   # always unpacked again from the zip just checked
[ -f "$S/SHA256SUMS" ] || stop "no SHA256SUMS in the zip"
chmod -R a+rX "$S"
while read -r h n; do n=${n#\*}
  [ "$(sha256sum "$S/$n" | cut -d' ' -f1)" = "$h" ] || stop "$n inside the zip does not match SHA256SUMS"
done < "$S/SHA256SUMS"
[ -d "$D" ] || { as_user "mkdir -p '$D'"; changed "folder $D created"; }
SAME=0
while read -r h n; do n=${n#\*}
  if [ -f "$D/$n" ] && cmp -s "$S/$n" "$D/$n"; then SAME=$((SAME+1))
  else as_user "mkdir -p \"\$(dirname '$D/$n')\" && cp '$S/$n' '$D/$n'" || stop "cannot copy $n"; changed "$n updated to release $V"; RESTART=1; fi
done < "$S/SHA256SUMS"
[ "$SAME" -gt 0 ] && ok "$SAME program file(s) already identical to release $V"

echo "3/8 settings"
# The user's own files are read as the user, first line only: a link to a file only root may read shows nothing.
uline() { as_user "head -n 1 '$1'" 2>/dev/null | cut -c1-64; }
if [ -s "$D/tv.txt" ]; then
  CUR=$(uline "$D/tv.txt")
  if [ "${CUR%:*}" = "$TVIP" ]; then ok "tv.txt is $CUR"
  else problem "tv.txt says $CUR, you gave $TVIP: kept. If the TV really moved: echo $TVIP:5555 > $D/tv.txt (as $U), then rerun"; fi
else as_user "echo '$TVIP:5555' > '$D/tv.txt'"; changed "tv.txt set to $TVIP:5555"; RESTART=1; fi
if [ -s "$D/adb.txt" ]; then
  A=$(uline "$D/adb.txt")
  [ "$A" = /usr/bin/adb ] && ok "adb.txt is /usr/bin/adb" || problem "adb.txt says ${A:-nothing readable}, expected /usr/bin/adb: kept, check it by hand"
else as_user "echo /usr/bin/adb > '$D/adb.txt'"; changed "adb.txt set to /usr/bin/adb"; RESTART=1; fi

echo "4/8 adb and the TV"
TV=$(uline "$D/tv.txt"); STATE=""
for try in 1 2 3; do
  STATE=$(as_user "adb connect $TV >/dev/null 2>&1; adb -s $TV get-state 2>&1" | tail -n 1)
  [ "$STATE" = device ] && break
  echo "  WAITING   the TV says: $STATE"
  echo "            HUMAN: look at the TV. If it asks \"Allow debugging?\", tick Always allow and choose OK."
  echo "            Nothing on screen: wake the TV with its own remote, check network debugging. Then press Enter."
  read -r _ < /dev/tty
done
[ "$STATE" = device ] && ok "the TV answers and allows this Pi" || stop "the TV does not answer (last state: $STATE). Fix it and run again"

echo "5/8 certificate and secrets (setup.py, no questions)"
B=$(for f in cert.pem key.pem token.txt admin.txt; do [ -s "$D/$f" ] && echo "$f"; done)
SL=/var/log/tv-remote-setup.log; : > "$SL"; chmod 600 "$SL"
as_user "cd '$D' && python3 setup.py < /dev/null" > "$SL" 2>&1
grep -q "all checks passed" "$SL" && ok "self-check: all checks passed" || problem "self-check did not pass: read $SL (it holds no secrets)"
for f in cert.pem key.pem token.txt admin.txt; do
  if echo "$B" | grep -qx "$f"; then ok "$f kept"
  elif [ -s "$D/$f" ]; then changed "$f created"; RESTART=1
  else problem "$f missing after setup: read $SL"; fi
done

echo "6/8 service"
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
if [ ! -f /etc/init.d/tv-remote ]; then cp "$T/tv-remote.initd" /etc/init.d/tv-remote; chmod 755 /etc/init.d/tv-remote; changed "service file /etc/init.d/tv-remote written"; RESTART=1
elif cmp -s "$T/tv-remote.initd" /etc/init.d/tv-remote; then ok "service file as expected"
else problem "/etc/init.d/tv-remote differs from this guide: kept. The differences (- this guide, + the file):"; diff "$T/tv-remote.initd" /etc/init.d/tv-remote | sed 's/^/            /'; fi
[ -x /etc/init.d/tv-remote ] || { chmod 755 /etc/init.d/tv-remote; changed "service file made executable"; }
if rc-update show default | grep -qw tv-remote; then ok "starts at boot (default runlevel)"
else rc-update add tv-remote default >/dev/null; changed "added to the default runlevel: starts at boot"; fi
if ! rc-service tv-remote status >/dev/null 2>&1; then rc-service tv-remote start >/dev/null 2>&1; changed "service started"
elif [ "$RESTART" = 1 ]; then rc-service tv-remote restart >/dev/null 2>&1; changed "service restarted to load the changes above"
else ok "service running, nothing new to load"; fi

echo "7/8 checks"
CERT=$(openssl x509 -in "$D/cert.pem" -noout -ext subjectAltName 2>/dev/null | grep -o 'IP Address:[0-9.]*' | cut -d: -f2)
ip -4 -o addr show scope global | grep -q " $CERT/" && ok "certificate made for this Pi's address $CERT" \
  || problem "certificate is for ${CERT:-nothing}, the Pi is $(ip -4 -o addr show scope global | awk '{print $4}' | head -1): see pi-all-in-one.md, Block 2"
L=""; for i in 1 2 3 4 5 6 7 8; do L=$(netstat -ltn 2>/dev/null | grep ":8765 "); [ -n "$L" ] && break; sleep 2; done
[ -n "$L" ] && ok "listening: $(echo "$L" | awk '{print $4}')" || problem "nothing listens on 8765 after 16 s: tail /var/log/tv-remote.err"
echo | openssl s_client -connect "$CERT:8765" 2>/dev/null | grep -q CONNECTED && ok "TLS answers on $CERT:8765" || problem "no TLS answer on $CERT:8765"
C=$(as_user "cd '$D' && python3 setup.py --check" 2>&1)
if echo "$C" | grep PROBLEM | grep -vq "no phone is paired"; then problem "health check: $(echo "$C" | grep PROBLEM | grep -v 'no phone is paired' | head -1 | sed 's/^ *PROBLEM *//')"
else ok "health check: no problem on the Pi's side"; fi
echo "$C" | grep -q "no phone is paired" && echo "  TODO      pair the phone (HUMAN, see below)"

echo "8/8 saved for the next boot (diskless only)"
if command -v lbu >/dev/null 2>&1; then
  LL=/etc/apk/protected_paths.d/lbu.list
  if grep -qx "+home/$U" "$LL" 2>/dev/null; then ok "home/$U is in the saved paths"
  else mkdir -p /etc/apk/protected_paths.d; echo "+home/$U" >> "$LL"; changed "home/$U added to the saved paths"; fi
  if lbu include -l 2>/dev/null | grep -q "etc/init.d/tv-remote"; then ok "service file is in the saved paths"
  else lbu include /etc/init.d/tv-remote; changed "service file added to the saved paths"; fi
  if [ -z "$(lbu status 2>/dev/null)" ]; then ok "nothing unsaved"
  else lbu commit -d && changed "saved with lbu commit -d"; [ -z "$(lbu status 2>/dev/null)" ] || problem "lbu status still lists files: run lbu status"; fi
else ok "not a diskless system: nothing to save"; fi

echo
echo "Next, by hand:"
echo "  HUMAN  reserve the Pi's address in the router (DHCP reservation) for this MAC:"
for i in wlan0 eth0; do A=$(ip -4 -o addr show "$i" 2>/dev/null | awk '{print $4}'); M=$(cat /sys/class/net/$i/address 2>/dev/null); [ -n "$A" ] && echo "         $i  $A  MAC $M"; done
echo "  HUMAN  pair the phone: the owner runs  cat $D/admin.txt  in their own terminal, opens https://$CERT:8765/<those words>"
echo "         on the phone, accepts the certificate warning and bookmarks it. The words are not printed here on purpose."
if [ "$P" = 0 ]; then echo "RESULT: OK, $N change(s), 0 problem(s)"; else echo "RESULT: DONE WITH $P PROBLEM(S), $N change(s): fix the PROBLEM lines, then run again"; fi
TV_INSTALL
sh "$F" <USER> <TV_IP>; rm -f "$F"
```

Expect on a first install: `CHANGED` lines for what was set up, `TODO pair the phone`, and `RESULT: OK, <n> change(s), 0 problem(s)`. Then pair the phone and run the same last line again: `RESULT: OK, 0 change(s), 0 problem(s)`.

Updating to a new release is the same command: only the files that differ are copied (one `CHANGED` line each), the service is restarted once, and the settings, the certificate and the secrets stay. On a Pi that accepts [only signed releases](pi-telegram-alerts.md#step-4-optional-human-accept-only-signed-releases) the signature is checked too, and a release without a good one stops here. With [Telegram alerts](pi-telegram-alerts.md) set up, `/update remote` runs this same block on the Pi from the chat (the TV must be on) and sends back the `CHANGED`, `PROBLEM` and `RESULT` lines, with any address and the user name replaced.

Not in this block, on purpose, because a wrong rule can lock everyone out of a headless Pi: the firewall ([Running on a Raspberry Pi](../computers.md#running-on-a-raspberry-pi), step 5, and the outbound rule in [../proofs/outbound-rule-2026-11-18.md](../proofs/outbound-rule-2026-11-18.md)) and a static address set on the Pi itself ([Guided](pi-guided.md), G7). The router reservation is the safe way to a fixed address.

### On a Pi with systemd (not tested)

Block 1 is written for OpenRC (Alpine). On a systemd system (for example Raspberry Pi OS), replace part 6/8 with this unit in `/etc/systemd/system/tv-remote.service`, then `systemctl daemon-reload` and `systemctl enable --now tv-remote`. Use `ss -ltn` instead of `netstat`, `apt install python3 adb openssl` instead of `apk add`, and put the output of `which adb` in `adb.txt`.

```ini
[Unit]
Description=Local TV remote (HTTPS, port 8765)
Wants=network-online.target
After=network-online.target

[Service]
User=<USER>
WorkingDirectory=/home/<USER>/tv-remote
Environment=HOME=/home/<USER>
ExecStart=/usr/bin/python3 remote_fast.py
StandardOutput=null
StandardError=journal
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

## Block 2. The page does not open (after a router or Pi restart, or anytime)

First, from the computer or the phone side: is the Pi there at all?

```sh
ping -c 3 <PI_IP>
```

Windows PowerShell: `Test-NetConnection <PI_IP> -Port 8765` (look at `PingSucceeded` and `TcpTestSucceeded`).

- No answer to ping: the Pi is off, its Wi-Fi did not come back, or it has a new address. HUMAN: look for the Pi in the router's device list. If it is not there, power the Pi off and on and wait 90 seconds.
- Ping answers, port does not: log in and paste the block below.

It **only reads**: it changes nothing, starts nothing, restarts nothing. Each `PROBLEM` line carries the exact command that fixes it. Run those by hand, one at a time, first one first, then run the doctor again.

```sh
F=$(mktemp) && cat > "$F" <<'TV_DOCTOR'
#!/bin/sh
# Read-only report on the TV remote. Usage: sh <this file> <USER>
U=${1:?usage: sh <this file> <USER>}; H=/home/$U; D=$H/tv-remote; P=0
ok()      { echo "  OK        $1"; }
problem() { P=$((P+1)); echo "  PROBLEM   $1"; echo "            fix: $2"; }
as_user() { su -s /bin/sh "$U" -c "export HOME=$H; $1"; }
echo "Pi up for: $(uptime | sed 's/.*up *//; s/,.*//')"
ip route | grep -q default && ok "network up, router $(ip route | awk '/default/ {print $3; exit}')" \
  || problem "no route to the router (Wi-Fi down?)" "rc-service wpa_supplicant restart && rc-service networking restart"
ME=$(ip -4 -o addr show scope global | awk '{print $4}' | cut -d/ -f1 | head -1)
CERT=$(openssl x509 -in "$D/cert.pem" -noout -ext subjectAltName 2>/dev/null | grep -o 'IP Address:[0-9.]*' | cut -d: -f2)
if [ -z "$CERT" ]; then problem "no certificate in $D" "the home folder was not saved (diskless?): run Block 1"
elif ip -4 -o addr show scope global | grep -q " $CERT/"; then ok "address $ME matches the certificate"
else problem "the Pi is $ME but the certificate is for $CERT (the router gave a new address)" \
  "HUMAN reserve $CERT for this Pi in the router and restart the Pi; or, with the owner's yes, as $U: cd $D && mv cert.pem cert.pem.old && mv key.pem key.pem.old && python3 setup.py </dev/null, then as root rc-service tv-remote restart, then pair the phone again"; fi
[ -s "$D/tv.txt" ] && ok "tv.txt present" || problem "tv.txt missing" "the home folder was not saved (diskless?): run Block 1"
rc-update show default | grep -qw tv-remote && ok "starts at boot" || problem "not in the default runlevel: it does not start at boot" "rc-update add tv-remote default"
if rc-service tv-remote status >/dev/null 2>&1; then ok "service running"
else problem "service not running ($(rc-service tv-remote status 2>&1 | grep -o 'status: [a-z]*'))" "rc-service tv-remote start"; fi
L=$(netstat -ltn 2>/dev/null | grep ":8765 ")
[ -n "$L" ] && ok "listening on $(echo "$L" | awk '{print $4}')" || problem "nothing listens on 8765" "read the last errors below; if empty, rc-service tv-remote restart"
if [ -n "$CERT" ]; then echo | openssl s_client -connect "$CERT:8765" 2>/dev/null | grep -q CONNECTED && ok "TLS answers on $CERT:8765" || problem "no TLS answer on $CERT:8765" "see the lines above"; fi
TV=$(as_user "head -n 1 '$D/tv.txt'" 2>/dev/null | cut -c1-64)   # read as the user: never a file only root may read
if [ -n "$TV" ]; then
  ping -c 2 -W 2 "${TV%:*}" >/dev/null 2>&1 && ok "TV ${TV%:*} answers ping" || problem "TV ${TV%:*} does not answer ping" "wake the TV with its own remote; if it has a new address, HUMAN reserve it in the router, then set tv.txt (as $U) and rc-service tv-remote restart"
  S=$(as_user "adb connect $TV >/dev/null 2>&1; adb -s $TV get-state 2>&1" | tail -n 1)
  case "$S" in device) ok "TV allows this Pi (adb: device)";;
    *unauthorized*) problem "TV asks for permission" "HUMAN accept \"Allow debugging?\" on the TV, tick Always allow";;
    *) problem "adb cannot reach the TV ($S)" "TV in standby, or network debugging off in its developer options";; esac
fi
if command -v lbu >/dev/null 2>&1; then
  [ -z "$(lbu status 2>/dev/null)" ] && ok "nothing unsaved (diskless)" || problem "unsaved changes, lost at the next boot: $(lbu status 2>/dev/null | tr '\n' ' ')" "lbu commit -d"
fi
echo "Last errors of the remote (no secrets in this file):"
tail -n 8 /var/log/tv-remote.err 2>/dev/null | sed 's/^/    /'
[ "$P" = 0 ] && echo "RESULT: OK on the Pi. Still failing on the phone: same Wi-Fi (not guest), no VPN, link https://$CERT:8765/..., firewall rule for 8765 (nft list ruleset | grep 8765)" \
  || echo "RESULT: $P PROBLEM(S). Run the first fix, then this doctor again."
TV_DOCTOR
sh "$F" <USER>; rm -f "$F"
```

Expect: `RESULT: OK on the Pi.` when the Pi side is fine. Otherwise the first `PROBLEM` and its `fix:` line.

Why "it works after a manual start but not after a restart" usually happens, in order of likelihood on the tested setup: the service is not in the default runlevel; on diskless Alpine something was not committed with `lbu commit -d`; the Pi got a new address from the router. The doctor checks all three. This is reasoned from the setup, not confirmed on your Pi until the doctor says so.
