# Raspberry Pi: Telegram alerts

Optional. The Pi sends you a Telegram message when the remote stops answering, when the Pi loses the network, when its address no longer matches the certificate (the phone cannot connect), when it comes back, and when the Pi has just started (a restart you did not ask for usually means a power cut). You can also write commands to the bot and get an answer within seconds: `/status` (the remote), `/pi` (temperature, CPU, memory, disk, power, fan, Wi-Fi), `/update remote`, `/update bot` or `/update all` (the remote to the latest release, these commands and alerts, or both, from GitHub, after it shows you the release and the SHA-256 of what would run and you confirm with a code), `/stop` and `/reopen` (the [security stop](../security.md#the-security-stop): nothing is sent to the TV, with a confirmation code), `/reboot` and `/shutdown` (clean, with a confirmation code). All messages are in English. It also forwards the remote's own security records (wrong secrets and lockouts, a phone or app paired, an outbound connection, a setting the TV changed by itself) within two minutes; this needs a remote newer than 2.1.2, which writes them to `alerts.txt` (when and what, never who). Once a day (09:07) it reminds you before the iPhone app (free Apple ID, 7 days) or the remote's certificate expires, and tells you about a new release of the remote or of Free My TV. Read the prompt and the rules in [README.md](README.md) first; the output lines are the same as in [All in one](pi-all-in-one.md) (`OK`, `CHANGED`, `PROBLEM`, `STOP`, `RESULT`).

What you need: a Telegram bot made with @BotFather (its token) and your chat id (write to the bot once, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser and read `"chat":{"id":...}`).

What it does not do: it never restarts the remote by itself (the service's `supervise-daemon` already does; only `/update remote`, when it installs a new release, and `/reboot` and `/shutdown`, confirmed with a code, with the whole Pi, stop it), never reads or sends a secret or a page link, never touches the firewall or the network settings. It reads `cert.pem` (the public certificate, for its address and end date), `version.txt`, and the TV address in `tv.txt` only to ping the TV and, for `/update remote`, to hand it to Block 1 on the Pi. It reads `version.txt` and `tv.txt` as the remote's user, first line only, so a link in that folder to a file only root may read shows nothing. The only data it sends to Telegram: the Pi's host name, yes/no for each check, the version, dates, uptime, temperature, CPU, memory, disk, power, fan and Wi-Fi figures, and the `CHANGED`, `PROBLEM` and `STOP` lines of an update, with any address and the remote's user name replaced. No address leaves the Pi.

Commands: the Pi asks Telegram for new messages (long polling, outbound only); nothing reaches the Pi from outside and no port is opened. Messages from any chat other than `TELEGRAM_CHAT_ID`, or written there by anyone but that same account (your private chat with the bot: in a group, only you), are ignored without an answer, and so are messages older than 5 minutes. The bot's token goes to `curl` on its input, never on its command line, so other users on the Pi cannot read it in the process list. A service (`/etc/init.d/tv-bot`, `tv-bot --forever` under `supervise-daemon`) keeps asking, so a reply comes in a few seconds; cron runs `tv-bot` every minute as a fallback, and it exits at once while the service runs. The commands are `/status`, `/pi`, `/iphone`, `/update`, `/reboot`, `/shutdown` and `/help`. These change something: `/iphone` (or `/iphone dd/mm`) records the day you imported the iPhone app, in `/etc/tv-alerts/iphone`; `/update bot` downloads this page as it is in the latest release (its tag on GitHub, never the `main` branch, where changes wait until they are released) and runs Step 2 again, `/update remote` downloads [All in one](pi-all-in-one.md) from the same release and runs its Block 1 with the user and the TV address of the installed service (Block 1 downloads the latest release and checks its SHA-256, as by hand), and `/update all` does both, the remote first; `/update` alone lists the three. Each runs in two steps, like `/reboot`: the bot first downloads the page (or both pages) into a folder only root can read (`/run/tv-update.d`) and answers with the release's tag, the first 12 characters of each page's SHA-256, the version installed now and a 4-digit code; only the same command with that code within 2 minutes (`/update remote 4821`) runs them, the very bytes it hashed, checked again, with no second download (for the remote, the latest release must also still be that tag, since Block 1 downloads its zip by itself). Any other message, or the code after 2 minutes, runs nothing (the same command without the right code asks again, with a new code). A latest release older than the remote's `version.txt` is refused before anything is downloaded ("Update refused: the latest release v3.0.0 is older than the installed v3.0.1"), for the bot as well; the same version again is allowed, as a repair. A page that does not download whole (its script must end with its closing line) runs nothing. As by hand, only what is published there runs, and Block 1 and Step 2 end with `lbu commit -d`. Block 1 needs the TV: `/update remote` first asks it, and if it does not answer it changes nothing and says so; `/reboot` and `/shutdown` answer with a 4-digit code and act only when you send the same command with that code within 2 minutes (`poweroff` and `reboot`: OpenRC stops the remote cleanly first). Before acting they tell Telegram the message was read, so a restart never reads it again, and they warn you when `lbu status` lists unsaved changes. State under `/etc/tv-alerts` is saved with `lbu commit -d` only when it is the only unsaved change on the Pi, so a change of yours is never committed by surprise. Release checks ask the public GitHub API, without a token.

Limit: the Pi watches itself. If it is switched off or frozen it cannot write; you learn it from the "Pi restarted" message when it comes back. Noticing a dead Pi from outside needs a heartbeat service on the internet, which this setup does not use.

Trust, for `/update`: what runs as root comes from GitHub over HTTPS, and nothing else vouches for it. The pages are trusted because GitHub's TLS says they come from this repository and because a release was published; whoever can publish a release here, or get around GitHub's TLS, decides what the Pi runs. Unless you do [Step 4](#step-4-optional-human-accept-only-signed-releases): from then on the Pi runs only a release signed with a key that is not on GitHub. What the two checks below add, with or without it: the confirmation shows you the tag and the start of each page's SHA-256 before anything runs, so a release you did not expect runs nothing, and you can compare the numbers with the release on another computer (`curl -fsSL https://raw.githubusercontent.com/sga95/tv-remote/<tag>/docs/agents/pi-all-in-one.md | sha256sum`); the downgrade check stops an older release, for example one marked as the latest again, from putting back a version with known flaws. Neither stops a harmful release that is newer than yours: only the signature of Step 4 does.

## Step 1. HUMAN: save the token and chat id on the Pi

As root. The token is typed without being shown and never reaches the shell history.

```sh
OLD=$(umask); umask 077; stty -echo; printf 'Bot token: '; read -r T; stty echo; echo; printf 'Chat id: '; read -r C
printf 'TELEGRAM_BOT_TOKEN=%s\nTELEGRAM_CHAT_ID=%s\n' "$T" "$C" > /etc/telegram-notify.env; unset T C; umask "$OLD"
ls -l /etc/telegram-notify.env
```

Expect: `-rw-------    1 root     root` in front of `/etc/telegram-notify.env`. Never `cat` this file to an agent.

## Step 2. Install the alerts

Runs as root. Idempotent: a second run must end with `RESULT: OK, 0 change(s), 0 problem(s)`.

Bot installed from an older version of this page (before 3.0.0): it reads the pages from `main` and does not find this block any more, so `/update bot` and `/update remote` answer "update failed" and change nothing. Run this block once by hand; from then on `/update` reads the latest release. A bot installed by 3.0.0 asks for no code: send it `/update bot` once (it runs at once, as it always did) to get the two steps and the downgrade check described above.

```sh
F=$(mktemp) && cat > "$F" <<'TV_ALERTS'
#!/bin/sh
# Install the Telegram alerts for the TV remote (Alpine, OpenRC, busybox crond). Idempotent.
set -u
N=0; P=0
ok()      { echo "  OK        $1"; }
changed() { N=$((N+1)); echo "  CHANGED   $1"; }
problem() { P=$((P+1)); echo "  PROBLEM   $1"; }
stop()    { echo "  STOP      $1"; echo "RESULT: STOPPED, $N change(s) made before stopping, $P problem(s)"; exit 1; }
[ "$(id -u)" = 0 ] || stop "run as root (su -)"
ENV=/etc/telegram-notify.env
[ -s "$ENV" ] || stop "$ENV missing: do Step 1 first"
[ "$(stat -c %a "$ENV")" = 600 ] && ok "$ENV is readable by root only" || { chmod 600 "$ENV"; changed "$ENV set to mode 600"; }
grep -q '^TELEGRAM_BOT_TOKEN=..' "$ENV" && grep -q '^TELEGRAM_CHAT_ID=..' "$ENV" && ok "$ENV has a token and a chat id" || stop "$ENV needs TELEGRAM_BOT_TOKEN= and TELEGRAM_CHAT_ID= lines: redo Step 1"
for pkg in curl jq; do
  command -v $pkg >/dev/null 2>&1 && ok "$pkg installed" || { apk add -q $pkg >/dev/null 2>&1 && changed "$pkg installed (apk add $pkg)" || problem "$pkg missing and apk add $pkg failed: run it by hand"; }
done

OLDBOT=$(cat /usr/local/bin/tv-bot /etc/init.d/tv-bot 2>/dev/null | cksum)
put() { # $1 = path; the file content comes on stdin
  T=$(mktemp); cat > "$T"
  if [ -f "$1" ] && cmp -s "$T" "$1"; then rm -f "$T"; ok "$1 up to date"
  else install -m 0755 "$T" "$1"; rm -f "$T"; changed "$1 written"; fi
}

put /usr/local/bin/tv-notify <<'SH'
#!/bin/sh
# tv-notify <alert|warn|info|ok> <title> [details] [button text] [button https url] : one Telegram
# card (bold title, host and time, quoted details, optional link button). Exit 0 sent, 1 not sent, 2 no config.
# In a terminal it also prints the card, so tv-status, tv-pi and the others show what they sent.
. /etc/telegram-notify.env 2>/dev/null
L=${1:-info}; T=${2:-}; DT=${3:-}; BT=${4:-}; BU=${5:-}
KB=""; case "$BU" in https://*) case "$BU$BT" in *'"'*|*'\'*) ;; *) KB="{\"inline_keyboard\":[[{\"text\":\"$BT\",\"url\":\"$BU\"}]]}";; esac;; esac
[ -n "${TELEGRAM_BOT_TOKEN:-}" ] && [ -n "${TELEGRAM_CHAT_ID:-}" ] && [ -n "$T" ] || exit 2
case "$L" in alert) I="🚨"; S=false;; warn) I="⚠️"; S=false;; ok) I="✅"; S=true;; *) I="📺"; S=true;; esac
esc() { printf '%s' "$1" | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g'; }
MSG="$I <b>$(esc "$T")</b>
<i>$(esc "$(hostname)") · $(date +'%d %b, %H:%M')</i>"
[ -n "$DT" ] && MSG="$MSG

<blockquote>$(esc "$DT")</blockquote>"
[ -t 1 ] && printf '%s %s\n%s\n' "$I" "$T" "$DT"   # run by hand in a terminal: show the card there too
command -v curl >/dev/null 2>&1 || exit 1   # Step 2 installs it
# The address holds the token: it goes to curl on its input (-K -), never on its command line, which other users can read.
OUT=$(printf 'url = "https://api.telegram.org/bot%s/sendMessage"\n' "$TELEGRAM_BOT_TOKEN" | curl -sS -m 15 -K - --data-urlencode "chat_id=$TELEGRAM_CHAT_ID" --data-urlencode "text=$MSG" -d "parse_mode=HTML" -d "disable_notification=$S" ${KB:+--data-urlencode "reply_markup=$KB"} 2>/dev/null)
case "$OUT" in *'"ok":true'*) exit 0;; *) exit 1;; esac
SH

put /usr/local/bin/tv-remote-watch <<'SH'
#!/bin/sh
# Run by cron every 2 minutes. Sends a message only when the state changes, and keeps
# trying while Telegram cannot be reached (no network), so a Wi-Fi drop is reported when it ends.
D=${TV_WATCH_DIR:-/run/tv-remote-watch}; mkdir -p "$D"; NOW=$(date +%s)
hm() { date -d "@$1" +%H:%M 2>/dev/null || date +%H:%M; }
mins() { echo $(( ($NOW - $1) / 60 )); }
# 1. first run since boot: a restart if the Pi is up for less than 15 minutes, else the watch just started
if [ ! -f "$D/boot" ]; then
  UP=$(cut -d. -f1 /proc/uptime)
  if [ "$UP" -lt 900 ]; then tv-notify warn "Pi restarted" "Up for $((UP / 60)) min. If you did not restart it, the power probably went out." && echo "$NOW" > "$D/boot"
  else tv-notify info "TV Remote watch active" "Pi up for $((UP / 86400)) days and $((UP % 86400 / 3600)) hours. Checking every 2 minutes." && echo "$NOW" > "$D/boot"; fi
fi
# 2. checks, first failure wins
WHY=""
GW=$(ip route 2>/dev/null | awk '/^default/ {print $3; exit}')
if [ -z "$GW" ]; then WHY="network: no route, Wi-Fi down?"
elif ! ping -c1 -W3 "$GW" >/dev/null 2>&1; then WHY="network: the router does not answer"
elif ! rc-service tv-remote status >/dev/null 2>&1; then WHY="tv-remote service stopped (rc-service tv-remote status)"
elif ! netstat -ltn 2>/dev/null | grep -q ':8765 '; then WHY="nothing listens on port 8765"
else
  DIR=$(sed -n 's/^directory="\(.*\)"$/\1/p' /etc/init.d/tv-remote 2>/dev/null)
  CERT=$(openssl x509 -in "$DIR/cert.pem" -noout -ext subjectAltName 2>/dev/null | grep -o 'IP Address:[0-9.]*' | cut -d: -f2)
  [ -z "$CERT" ] || ip -4 -o addr show scope global | grep -q " $CERT/" || WHY="the Pi's address changed and the certificate no longer matches: the phone cannot connect. Fix: the doctor in pi-all-in-one"
fi
STATE=$(cat "$D/state" 2>/dev/null)   # empty = up, else "<since> <reason>"
PEND=$(cat "$D/pending" 2>/dev/null)  # a message still to send
if [ -n "$WHY" ] && [ -z "$STATE" ]; then
  echo "$NOW $WHY" > "$D/state"; PEND="alert|TV Remote not answering|Since $(hm "$NOW")
Cause: $WHY"
elif [ -z "$WHY" ] && [ -n "$STATE" ]; then
  SINCE=${STATE%% *}; rm -f "$D/state"
  PEND="ok|TV Remote back online|Down since $(hm "$SINCE") for $(mins "$SINCE") min
Cause: ${STATE#* }"
fi
if [ -n "$PEND" ]; then
  PL=${PEND%%|*}; PR=${PEND#*|}
  if tv-notify "$PL" "${PR%%|*}" "${PR#*|}"; then rm -f "$D/pending"; else echo "$PEND" > "$D/pending"; fi
fi
# 3. security records written by the remote itself (alerts.txt in its folder, a link to /run: memory only)
DIR=$(sed -n 's/^directory="\(.*\)"$/\1/p' /etc/init.d/tv-remote 2>/dev/null)
U=$(sed -n 's/^command_user="\([^:"]*\).*$/\1/p' /etc/init.d/tv-remote 2>/dev/null)
A=/run/tv-remote/alerts.txt
if [ -n "$U" ] && [ -L "$DIR/alerts.txt" ]; then
  [ -f "$A" ] || { mkdir -p /run/tv-remote; install -m 600 -o "$U" -g "$U" /dev/null "$A"; }
  SZ=$(wc -c < "$A"); OFF=$(cat "$D/alerts-off" 2>/dev/null || echo "$SZ"); HD=$(head -c 19 "$A")
  # the remote empties the file past 64 KB: smaller, or a different first line, means start again from 0
  { [ "$SZ" -lt "$OFF" ] || [ "$HD" != "$(cat "$D/alerts-head" 2>/dev/null || echo "$HD")" ]; } && OFF=0
  echo "$HD" > "$D/alerts-head"
  if [ "$SZ" -gt "$OFF" ]; then
    NEW=$(tail -c +$((OFF + 1)) "$A" | cut -c12- | tail -n 10)
    N=$(tail -c +$((OFF + 1)) "$A" | grep -c .)
    echo "$NEW" | grep -Eq 'LOCKED|locked out|OUTBOUND|INBOUND|paired|not paired' && LV=alert || LV=warn
    tv-notify "$LV" "Security: $N events from the remote" "$NEW${N:+
Details in the owner panel.}" && echo "$SZ" > "$D/alerts-off"
  else echo "$SZ" > "$D/alerts-off"; fi
fi
exit 0
SH

put /usr/local/bin/tv-status <<'SH'
#!/bin/sh
# tv-status : sends the owner a status card of the TV remote and the Pi. Read only.
# Sends no address, secret or link: only yes/no, versions, dates and counters.
DIR=$(sed -n 's/^directory="\(.*\)"$/\1/p' /etc/init.d/tv-remote 2>/dev/null)
TU=$(sed -n 's/^command_user="\([^:"]*\).*$/\1/p' /etc/init.d/tv-remote 2>/dev/null)
uline() { [ -n "$TU" ] && su -s /bin/sh "$TU" -c "head -n 1 '$1'" 2>/dev/null </dev/null | cut -c1-40; }   # as the remote's user, first line
W=${TV_WATCH_DIR:-/run/tv-remote-watch}
yes() { echo "✅ $1"; }
no()  { echo "❌ $1"; }
L=$(
  rc-service tv-remote status >/dev/null 2>&1 && yes "Service running" || no "Service stopped"
  netstat -ltn 2>/dev/null | grep -q ':8765 ' && yes "Port 8765 listening" || no "Port 8765 closed"
  [ -e "$DIR/stop.txt" ] && no "Stopped for security: /reopen once the fix is installed"
  GW=$(ip route 2>/dev/null | awk '/^default/ {print $3; exit}')
  [ -n "$GW" ] && ping -c1 -W3 "$GW" >/dev/null 2>&1 && yes "Network and router ok" || no "Network down or router silent"
  CERT=$(openssl x509 -in "$DIR/cert.pem" -noout -ext subjectAltName 2>/dev/null | grep -o 'IP Address:[0-9.]*' | cut -d: -f2)
  if [ -z "$CERT" ]; then no "Certificate not found"
  elif ip -4 -o addr show scope global | grep -q " $CERT/"; then yes "Address matches the certificate"
  else no "Address changed: the phone cannot connect"; fi
  TV=$(uline "$DIR/tv.txt" | cut -d: -f1 | tr -cd '0-9.')
  [ -n "$TV" ] && ping -c1 -W3 "$TV" >/dev/null 2>&1 && yes "TV on the network" || no "TV not answering (off or off the network)"
)
BAD=$(printf "%s\n" "$L" | grep -c "❌")
V=$(uline "$DIR/version.txt" | tr -cd '0-9A-Za-z.+-'); V=${V:-?}
EXP=$(openssl x509 -in "$DIR/cert.pem" -noout -enddate 2>/dev/null | cut -d= -f2)
[ -n "$EXP" ] && EXP=$(date -d "$(echo "$EXP" | sed 's/ GMT$//')" +"%d %b %Y" 2>/dev/null || echo "$EXP")
UP=$(cut -d. -f1 /proc/uptime); T=$(cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null)
MEM=$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)
OPEN=$(cat "$W/state" 2>/dev/null)
IPH=$(cat /etc/tv-alerts/iphone 2>/dev/null); [ -n "$IPH" ] && IPH="
iPhone app valid until $(date -d "@$((IPH + 7 * 86400))" +"%d %b")"
INFO="Version $V · certificate until ${EXP:-?}
Pi up $((UP / 86400)) d $((UP % 86400 / 3600)) h · ${T:+$((T / 1000)) °C · }$MEM MB free$IPH${OPEN:+
Alert open since $(date -d "@${OPEN%% *}" +%H:%M): ${OPEN#* }}"
if [ "$BAD" = 0 ]; then tv-notify ok "All good" "$L
$INFO"; else tv-notify warn "$BAD checks failing" "$L
$INFO"; fi
SH

put /usr/local/bin/tv-bot <<'SH'
#!/bin/sh
# tv-bot [--forever] : answers the owner's commands on Telegram. Long polling, outbound only: the Pi
# asks Telegram, nothing reaches the Pi from outside. Any chat but TELEGRAM_CHAT_ID is ignored, and so is
# any message written by another account than that one (a group member) or older than 5 minutes.
# --forever: run by the service /etc/init.d/tv-bot, never stops, so a reply comes in a few seconds.
# Without it: run by cron every minute as a fallback; it exits at once while the service runs.
PATH=/usr/local/bin:/usr/local/sbin:/usr/bin:/usr/sbin:/bin:/sbin; export PATH
exec 9>/run/tv-bot.lock
if [ "${1:-}" = --forever ]; then flock 9; END=0; else flock -n 9 || exit 0; END=$(( $(date +%s) + 50 )); fi
. /etc/telegram-notify.env 2>/dev/null
[ -n "${TELEGRAM_BOT_TOKEN:-}" ] && [ -n "${TELEGRAM_CHAT_ID:-}" ] || { [ "$END" = 0 ] && sleep 300; exit 2; }
W=${TV_WATCH_DIR:-/run/tv-remote-watch}; mkdir -p "$W"; CF=/run/tv-bot-confirm
tg() { # $1 = method and query, then curl's options. The address holds the token: curl gets it on its input, never on its command line.
  TGM=$1; shift; printf 'url = "https://api.telegram.org/bot%s/%s"\n' "$TELEGRAM_BOT_TOKEN" "$TGM" | curl -sS -K - "$@"; }
typing() { tg sendChatAction -m 5 -d "chat_id=$TELEGRAM_CHAT_ID" -d action=typing >/dev/null 2>&1 9>&-; }
power() { # $1 = /shutdown or /reboot, $2 = the code typed, $3 = update id. Two steps: a code, then the code back.
  if [ -n "$2" ] && [ -s "$CF" ] && read -r c code t < "$CF" && [ "$c" = "$1" ] && [ "$code" = "$2" ] && [ $(( $(date +%s) - ${t:-0} )) -lt 120 ]; then
    rm -f "$CF"
    tg "getUpdates?offset=$(($3 + 1))&timeout=0" -m 10 >/dev/null 2>&1 9>&-   # confirmed: never read again after the restart
    if [ "$1" = /shutdown ]; then
      tv-notify warn "Pi shutting down" "The remote stops cleanly in a few seconds.
To switch it on again: unplug and plug in the power (or press the Pi 5's button)."
      sleep 3; poweroff
    else
      tv-notify warn "Pi rebooting" "Back in 1-2 minutes: you will get \"Pi restarted\"."
      sleep 3; reboot
    fi
  else
    n=$(od -An -N2 -tu2 /dev/urandom 2>/dev/null | tr -dc 0-9); code=$(( ${n:-$$} % 9000 + 1000 )); echo "$1 $code $(date +%s)" > "$CF"
    [ "$1" = /shutdown ] && what="Shut down" || what="Reboot"
    U=""; command -v lbu >/dev/null 2>&1 && [ -n "$(lbu status 2>/dev/null)" ] && U="
Careful: there are changes not saved with lbu, they will be lost. First: lbu commit -d"
    tv-notify warn "$what the Pi?" "Send $1 $code within 2 minutes to confirm. Otherwise nothing happens.$U"
  fi
}
asuser() { su -s /bin/sh "$TU" -c "$1" 2>/dev/null 9>&- </dev/null; }   # as the remote's user, never as root in its folder
hold() { # $1 = /stop or /reopen, $2 = the code typed. The security stop: a file stop.txt next to the remote, which reads it at every
  # request: the page becomes the service page and nothing is sent to the TV. Same two steps as power.
  TU=$(sed -n 's/^command_user="\([^:"]*\).*$/\1/p' /etc/init.d/tv-remote 2>/dev/null)
  TD=$(sed -n 's/^directory="\(.*\)"$/\1/p' /etc/init.d/tv-remote 2>/dev/null)
  if [ -z "$TU" ] || ! asuser "grep -q '^STOP_FILE = ' '$TD/remote_fast.py'"; then
    tv-notify warn "Not possible" "The remote installed here is older than the security stop: /update remote first. To switch it off meanwhile, on the Pi: rc-service tv-remote stop"
  elif [ -n "$2" ] && [ -s "$CF" ] && read -r c code t < "$CF" && [ "$c" = "$1" ] && [ "$code" = "$2" ] && [ $(( $(date +%s) - ${t:-0} )) -lt 120 ]; then
    rm -f "$CF"
    if [ "$1" = /stop ]; then asuser "echo on > '$TD/stop.txt'"; else asuser "rm -f '$TD/stop.txt'"; fi
    KEEP=""; [ "$(tv-save-state)" = OK ] || KEEP="
Careful: not saved, a restart of the Pi would undo this. There are other unsaved changes: lbu commit -d"
    if [ "$1" = /stop ] && [ -e "$TD/stop.txt" ]; then tv-notify warn "Remote stopped for security" "The page says so, and nothing is sent to the TV. Install the fix, then /reopen.$KEEP"
    elif [ "$1" = /reopen ] && [ ! -e "$TD/stop.txt" ]; then tv-notify ok "Remote open again" "It works again within a few seconds.$KEEP"
    else tv-notify alert "Nothing changed" "$TD/stop.txt could not be written or removed: look at it on the Pi."; fi
  else
    n=$(od -An -N2 -tu2 /dev/urandom 2>/dev/null | tr -dc 0-9); code=$(( ${n:-$$} % 9000 + 1000 )); echo "$1 $code $(date +%s)" > "$CF"
    if [ "$1" = /stop ]; then tv-notify warn "Stop the remote for security?" "For a 0-day or a critical flaw in something it uses. Nothing is sent to the TV until /reopen. Send /stop $code within 2 minutes to confirm."
    else tv-notify warn "Open the remote again?" "Only once the flaw is closed: the fix is installed. Send /reopen $code within 2 minutes to confirm."; fi
  fi
}
while :; do
  if [ "$END" = 0 ]; then WAIT=50; else WAIT=$(( END - $(date +%s) )); [ "$WAIT" -gt 0 ] || break; fi
  OFF=$(cat "$W/offset" 2>/dev/null || echo 0)
  R=$(tg "getUpdates?offset=$OFF&timeout=$WAIT&allowed_updates=%5B%22message%22%5D" -m $((WAIT + 10)) 2>/dev/null 9>&-) || { sleep 5; continue; }
  case "$R" in *'"ok":true'*) ;; *) sleep 10; continue ;; esac   # wrong token or another poller: no fast loop
  NOW=$(date +%s)
  echo "$R" | jq -r --arg c "$TELEGRAM_CHAT_ID" '.result[]? | [.update_id, (((.message.chat.id // 0 | tostring) == $c) and ((.message.from.id // 0 | tostring) == $c)), (.message.date // 0), ((.message.text // "") | split(" ")[0] | split("@")[0] | ascii_downcase), ((.message.text // "") | split(" ")[1] // ""), ((.message.text // "") | split(" ")[2] // "")] | @tsv' |
  while IFS="$(printf '\t')" read -r id mine when cmd arg arg2; do
    echo $((id + 1)) > "$W/offset"
    [ "$mine" = true ] || continue                # someone else: ignored, no answer
    [ $((NOW - when)) -lt 300 ] || continue       # older than 5 minutes (Pi was off): ignored
    typing
    case "$cmd" in
      /status) tv-status ;;
      /pi|/temp|/cpu) tv-pi ;;
      /iphone) tv-iphone "$arg" ;;
      /update) a=$(printf %s "$arg" | tr 'A-Z' 'a-z'); WH=""
        case "$a" in
          remote) WH="the remote, to the latest release (Block 1 of pi-all-in-one)" ;;
          bot) WH="these commands and the alerts (Step 2)" ;;
          all) WH="the remote, then these commands and the alerts" ;;
        esac
        # Two steps, as /reboot: tv-update first answers with the release, the SHA-256 of each page and a code; only the
        # same command with that code, within 2 minutes, runs the pages it downloaded then.
        if [ -z "$WH" ]; then tv-notify info "Update what?" "/update remote  the TV remote, to the latest release (the TV must be on)
/update bot  these commands and the alerts
/update all  both, the remote first
Each answers with the release and a code: send it back within 2 minutes to install."
        elif [ -n "$arg2" ] && [ -s "$CF" ] && read -r c code t < "$CF" && [ "$c" = "/update-$a" ] && [ "$code" = "$arg2" ] && [ $(( $(date +%s) - ${t:-0} )) -lt 120 ]; then
          rm -f "$CF"; tv-notify info "Updating $a" "Confirmed: $WH. The result follows shortly."
          setsid tv-update run "$a" </dev/null >/dev/null 2>&1 9>&- &
        else tv-notify info "Checking the update" "From GitHub: $WH. The release, the SHA-256 of what would run and a code to confirm follow shortly."
          setsid tv-update prepare "$a" </dev/null >/dev/null 2>&1 9>&- &
        fi ;;
      /shutdown) power /shutdown "$arg" "$id" ;;
      /reboot) power /reboot "$arg" "$id" ;;
      /stop|/reopen) hold "$cmd" "$arg" ;;
      /start|/help) tv-notify info "Commands" "/status  the remote and the Pi
/pi  Pi health: temperature, CPU, memory, disk, power
/iphone  iPhone app imported today (or /iphone dd/mm): reminder before the 7 days end
/update remote, bot or all  the remote, these commands, or both, from GitHub (asks for a code)
/stop  security stop: the remote sends nothing to the TV (asks for a code)
/reopen  end the security stop (asks for a code)
/shutdown  shut the Pi down cleanly (asks for a code)
/reboot  restart the Pi (asks for a code)" ;;
      *) tv-notify info "Unknown command" "Send /status, /pi or /help" ;;
    esac
  done
done
exit 0
SH

put /usr/local/bin/tv-pi <<'SH'
#!/bin/sh
# tv-pi : sends the owner a health card of the Pi: temperature, CPU (measured over 1 second), memory,
# disk, power supply and throttling, fan, Wi-Fi signal. Read only. Sends no address.
L=""; BAD=0
add() { L="${L:+$L
}$1"; }
T=$(cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null)
if [ -n "$T" ]; then T=$((T / 1000))
  if [ "$T" -ge 80 ]; then add "🔥 CPU at $T °C: the Pi slows down from 80 °C"; BAD=$((BAD + 1))
  elif [ "$T" -ge 70 ]; then add "⚠️ CPU at $T °C: hot"; BAD=$((BAD + 1))
  else add "✅ CPU at $T °C"; fi
fi
cpu() { awk '/^cpu / {printf "%d %d\n", $2+$3+$4+$5+$6+$7+$8+$9, $5+$6}' /proc/stat; }
set -- $(cpu); T1=${1:-0}; I1=${2:-0}; sleep 1; set -- $(cpu); D=$(( ${1:-0} - T1 )); ID=$(( ${2:-0} - I1 ))
NC=$(grep -c '^processor' /proc/cpuinfo); read -r L1 L5 L15 _ < /proc/loadavg
F=$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq 2>/dev/null); FM=$(cat /sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq 2>/dev/null)
FQ=""; [ -n "$F" ] && FQ=" · $((F / 1000))${FM:+/$((FM / 1000))} MHz"
if [ "$D" -gt 0 ]; then U=$(( 100 * (D - ID) / D ))
  [ "$U" -ge 90 ] && { add "⚠️ CPU busy: $U%"; BAD=$((BAD + 1)); } || add "✅ CPU use $U%"
fi
add "    load $L1 $L5 $L15 on $NC cores$FQ"
MT=$(awk '/^MemTotal/ {print int($2/1024)}' /proc/meminfo); MA=$(awk '/^MemAvailable/ {print int($2/1024)}' /proc/meminfo)
if [ -n "$MT" ] && [ -n "$MA" ] && [ "$MT" -gt 0 ]; then
  [ $((MA * 100 / MT)) -lt 10 ] && { add "⚠️ Memory almost full: $MA MB free of $MT"; BAD=$((BAD + 1)); } || add "✅ Memory: $MA MB free of $MT"
fi
disk() { # $1 = mount point, $2 = name
  set -- "$1" "$2" $(df -P "$1" 2>/dev/null | awk 'NR==2 {p=$5; sub("%","",p); printf "%d %d\n", p, $4/1024}')
  [ -n "${3:-}" ] || return 0
  if [ "$3" -ge 90 ]; then add "⚠️ $2 $3% full ($4 MB free)"; BAD=$((BAD + 1)); else add "✅ $2 $3% used ($4 MB free)"; fi
}
disk / "Disk"
M=$(sed -n 's/^LBU_MEDIA=//p' /etc/lbu/lbu.conf 2>/dev/null | tr -d '"'"'")
[ -n "$M" ] && grep -q " /media/$M " /proc/mounts && disk "/media/$M" "Boot card"
TF=$(find /sys/devices/platform -maxdepth 3 -name get_throttled 2>/dev/null | head -n 1)
TH=$(vcgencmd get_throttled 2>/dev/null | sed -n 's/^throttled=0x//p'); [ -n "$TH" ] || { [ -n "$TF" ] && TH=$(cat "$TF" 2>/dev/null); }
TH=${TH#0x}; case "$TH" in ''|*[!0-9a-fA-F]*) TH="" ;; *) TH=$((0x$TH)) ;; esac
if [ -n "$TH" ]; then
  if [ $((TH & 1)) != 0 ]; then add "⚠️ Under-voltage now: weak power supply or long cable"; BAD=$((BAD + 1))
  elif [ $((TH & 14)) != 0 ]; then add "⚠️ CPU slowed down now (heat or power)"; BAD=$((BAD + 1))
  elif [ $((TH >> 16 & 15)) != 0 ]; then add "⚠️ Power ok now, but there was under-voltage or a slow-down since boot"; BAD=$((BAD + 1))
  else add "✅ Power ok, never slowed down since boot"; fi
fi
for f in /sys/class/hwmon/hwmon*/fan1_input; do
  [ -r "$f" ] || continue; R=$(cat "$f" 2>/dev/null)
  [ -n "$R" ] && { [ "$R" -gt 0 ] && add "🌀 Fan at $R rpm" || add "🌀 Fan stopped"; }; break
done
WL=$(awk 'NR > 2 {sub(":","",$1); sub("\\.$","",$4); print $1, int($4); exit}' /proc/net/wireless 2>/dev/null)
if [ -n "$WL" ]; then set -- $WL
  if [ "$2" -ge -60 ]; then add "📶 Wi-Fi $2 dBm: good"; elif [ "$2" -ge -70 ]; then add "📶 Wi-Fi $2 dBm: fair"
  else add "⚠️ Wi-Fi $2 dBm: weak"; BAD=$((BAD + 1)); fi
fi
UP=$(cut -d. -f1 /proc/uptime)
add "Up $((UP / 86400)) d $((UP % 86400 / 3600)) h · $(ls -d /proc/[0-9]* 2>/dev/null | wc -l) processes"
if [ "$BAD" = 0 ]; then tv-notify ok "Pi healthy" "$L"; else tv-notify warn "Pi: $BAD things to look at" "$L"; fi
SH

put /usr/local/bin/tv-verify <<'SH'
#!/bin/sh
# tv-verify <zip> <version> : is this the release its owner signed? The signature is <zip>.sig. Prints one line; exit 0
# only when it was made, for this use, with a key in /etc/tv-alerts/release-keys (one public key per line, put there by
# hand in Step 4, never by an update) and the zip itself says it is that version: an old signed zip under a new number
# is refused. Used by tv-update and by Block 1 of pi-all-in-one, only on a Pi that has that file.
Z=$1; V=$2; K=/etc/tv-alerts/release-keys
command -v ssh-keygen >/dev/null 2>&1 || { echo "Cannot check the signature: ssh-keygen is missing (apk add openssh-keygen)"; exit 1; }
A=$(mktemp) || { echo "Cannot check the signature: no room for a temporary file"; exit 1; }
trap 'rm -f "$A"' EXIT
sed -n 's/^\(ssh-ed25519 [A-Za-z0-9+/=]*\).*$/release namespaces="tv-remote-release" \1/p' "$K" > "$A" 2>/dev/null
[ -s "$A" ] || { echo "Cannot check the signature: no public key in $K"; exit 1; }
[ -s "$Z.sig" ] || { echo "Release $V is not signed"; exit 1; }
ssh-keygen -Y verify -f "$A" -I release -n tv-remote-release -s "$Z.sig" < "$Z" >/dev/null 2>&1 \
  || { echo "THE SIGNATURE OF RELEASE $V IS NOT GOOD: do not install it, look at the release on GitHub"; exit 1; }
[ "$(unzip -p "$Z" "tv-remote-$V/version.txt" 2>/dev/null)" = "$V" ] || { echo "The signed zip is not version $V: do not install it, look at the release on GitHub"; exit 1; }
echo "Signature good: release $V is signed with a key of this Pi"
SH

put /usr/local/bin/tv-update <<'SH'
#!/bin/sh
# tv-update <prepare|run> <remote|bot|all> : brings up to date, as published in the latest release on GitHub (the
# pages at its tag, never main), the remote (Block 1 of pi-all-in-one: the latest release, its SHA-256 checked) and/or
# these commands and alerts (Step 2 of this page). Started by /update, detached from the bot (an install may restart
# a service), in two steps. prepare: refuses a release older than the installed remote, downloads the pages to a
# folder only root can read, and sends the tag, the start of each page's SHA-256 and a code. run: started by the bot
# once the owner sent that code back within 2 minutes; runs those same bytes (no second download), one card per part.
# Addresses and the remote's user name in what it sends are replaced: no address leaves the Pi.
# With /etc/tv-alerts/release-keys (Step 4) prepare takes the pages out of the release's zip, once its signature is good.
PATH=/usr/local/bin:/usr/local/sbin:/usr/bin:/usr/sbin:/bin:/sbin; export PATH
umask 077   # its logs and downloads: root only
exec 8>/run/tv-update.lock; flock -n 8 || { tv-notify info "Update already running" "The result follows when it ends."; exit 0; }
TU=$(sed -n 's/^command_user="\([^:"]*\).*$/\1/p' /etc/init.d/tv-remote 2>/dev/null)
TD=$(sed -n 's/^directory="\(.*\)"$/\1/p' /etc/init.d/tv-remote 2>/dev/null)
uline() { [ -n "$TU" ] && su -s /bin/sh "$TU" -c "head -n 1 '$1'" 2>/dev/null 8>&- </dev/null | cut -c1-64; }   # as the remote's user, first line
KEYS=/etc/tv-alerts/release-keys   # there: only a release signed with a key in it runs. Not there: no signature is asked
PD=/run/tv-update.d   # the pages waiting for the owner's code: under /run, which only root may write; root only
# The user name as a whole word (twice: "u:u" has two that share the ":").
W="(^|[^A-Za-z0-9_.-])$TU([^A-Za-z0-9_.-]|\$)"
mask() { sed -E 's/[0-9]{1,3}(\.[0-9]{1,3}){3}/<address>/g' | if [ -n "$TU" ]; then sed -E "s#$W#\1<user>\2#g; s#$W#\1<user>\2#g"; else cat; fi; }
older() { # true if version $1 is older than $2: number by number (v3.0.9 < v3.0.10 < v3.1), a missing number counts 0,
  # and a pre-release comes before its release (3.1.0-beta < 3.1.0-beta.2 < 3.1.0). In awk: busybox has no sort -V.
  awk -v a="${1#v}" -v b="${2#v}" 'BEGIN {
    i = index(a, "-"); pa = i ? substr(a, i + 1) : ""; if (i) a = substr(a, 1, i - 1)
    i = index(b, "-"); pb = i ? substr(b, i + 1) : ""; if (i) b = substr(b, 1, i - 1)
    n = split(a, x, "."); m = split(b, y, "."); if (m > n) n = m
    for (i = 1; i <= n; i++) if (x[i] + 0 != y[i] + 0) exit (x[i] + 0 < y[i] + 0) ? 0 : 1
    if (pa == pb || pa == "") exit 1
    if (pb == "") exit 0
    n = split(pa, p, "."); m = split(pb, q, ".")
    for (i = 1; i <= n && i <= m; i++) if (p[i] != q[i]) {
      if (p[i] ~ /^[0-9]+$/ && q[i] ~ /^[0-9]+$/) exit (p[i] + 0 < q[i] + 0) ? 0 : 1
      exit (p[i] < q[i]) ? 0 : 1
    }
    exit (n < m) ? 0 : 1
  }'
}
name() { [ "$1" = remote ] && echo Remote || echo Bot; }   # $1 = remote or bot: its name on the cards,
page() { [ "$1" = remote ] && echo pi-all-in-one.md || echo pi-telegram-alerts.md; }   # its page,
ends() { [ "$1" = remote ] && echo TV_INSTALL || echo TV_ALERTS; }   # the line that ends its script.
script() { # $1 = remote or bot: the script of its downloaded page, to $PD/$1.sh. Only a page that came whole has
  # one: its script reached its closing line, and the shell reads it without error.
  awk -v e="$(ends "$1")" -v q="'" '!f && index($0, "<<" q e q) {f=1; next} f && $0 == e {d=1; exit} f; END {exit !d}' "$PD/$1.md" > "$PD/$1.sh" \
    && [ -s "$PD/$1.sh" ] && sh -n "$PD/$1.sh"
}
signed() { # the zip of release $TAG and its signature, to $PD/release.zip, checked. Prints why, exit 0 only if good.
  U=https://github.com/sga95/tv-remote/releases/download/$TAG/tv-remote-${TAG#v}.zip
  curl -fsSL -m 60 -o "$PD/release.zip" "$U" 2>/dev/null || { echo "Could not download the zip of $TAG (network or GitHub down)"; return 1; }
  case "$(curl -sSL -m 30 -o "$PD/release.zip.sig" -w '%{http_code}' "$U.sig" 2>/dev/null)" in 200) ;;
    404) echo "Release $TAG is not signed yet"; return 1 ;;
    *) echo "Could not download the signature of $TAG (network or GitHub down)"; return 1 ;; esac
  tv-verify "$PD/release.zip" "${TAG#v}"
}
fetch() { # $1 = remote or bot: its page, to $PD/$1.md. Out of the zip whose signature is good, else from GitHub at the tag.
  if [ -e "$KEYS" ]; then unzip -p "$PD/release.zip" "tv-remote-${TAG#v}/docs/agents/$(page "$1")" 2>/dev/null > "$PD/$1.md"
  else curl -fsS -m 30 -o "$PD/$1.md" "https://raw.githubusercontent.com/sga95/tv-remote/$TAG/docs/agents/$(page "$1")" 2>/dev/null; fi
}
latest() { # the tag of the latest release, or nothing
  T=$(curl -fsS -m 30 https://api.github.com/repos/sga95/tv-remote/releases/latest 2>/dev/null | jq -r '.tag_name // empty' 2>/dev/null)
  echo "$T" | grep -Eqx 'v[0-9][0-9.]*' && echo "$T"
}
prepare() { # $1 = remote, bot or all: download, show, ask for the code. Runs nothing.
  TAG=$(latest)
  V=$(uline "$TD/version.txt" | tr -cd '0-9A-Za-z.+-')
  # Never back: a latest release older than the remote installed here (taken back on GitHub, or an answer that is not
  # GitHub's) runs nothing, the bot part included. The same version again is allowed: that is a repair.
  if [ -n "$TAG" ] && [ -n "$V" ] && older "$TAG" "$V"; then
    tv-notify warn "Update refused" "The latest release $TAG is older than the installed v${V#v}: nothing runs, nothing changed. Look at the releases on GitHub before you try again."; return
  fi
  rm -f "$PD"/*; mkdir -p "$PD"
  case "$1" in all) PARTS="remote bot" ;; *) PARTS=$1 ;; esac
  L="Signature: not checked, this Pi has no key.
"
  if [ -e "$KEYS" ] && [ -n "$TAG" ]; then
    if L=$(signed); then L="$L.
"
    else rm -f "$PD"/*; tv-notify warn "Update refused" "$L. Nothing runs, nothing changed: the remote goes on as it is."; return; fi
  fi
  for p in $PARTS; do
    if [ -n "$TAG" ] && fetch "$p" && script "$p"; then
      sha256sum "$PD/$p.md" | cut -d' ' -f1 > "$PD/$p.sum"
      L="$L$(page "$p")  SHA-256 $(cut -c1-12 "$PD/$p.sum")
"
    else
      rm -f "$PD"/*
      tv-notify warn "$(name "$p"): update failed" "Could not download $(page "$p") of the latest release (${TAG:-no release found}) from GitHub whole (network or GitHub down). Nothing changed."; return
    fi
  done
  n=$(od -An -N2 -tu2 /dev/urandom 2>/dev/null | tr -dc 0-9); code=$(( ${n:-$$} % 9000 + 1000 ))
  echo "$1 $TAG $(date +%s)" > "$PD/what"
  echo "/update-$1 $code $(date +%s)" > /run/tv-bot-confirm   # tv-bot checks it, as for /reboot
  tv-notify info "Update $1 to $TAG?" "${L}Installed now: ${V:-unknown}.
Send /update $1 $code within 2 minutes to run exactly these pages. Otherwise nothing happens."
}
run() { # $1 = remote or bot, then the script's arguments: the page prepare downloaded, its SHA-256 checked again, run, one card.
  P=$1; shift; WHAT=$(name "$P"); E=$(ends "$P"); LOG=/run/tv-update-$(echo "$E" | tr 'A-Z_' 'a-z-').log
  # The bytes whose SHA-256 the owner saw, and no others: nothing is downloaded between the code and the run.
  if [ -s "$PD/$P.sum" ] && [ "$(sha256sum "$PD/$P.md" 2>/dev/null | cut -d' ' -f1)" = "$(cat "$PD/$P.sum")" ] && script "$P"; then
    rm -f "$LOG"; sh "$PD/$P.sh" "$@" > "$LOG" 2>&1 8>&- </dev/null
    RES=$(grep '^RESULT' "$LOG" | tail -n 1)
    DET=$(grep -E '^  (CHANGED|PROBLEM|STOP) ' "$LOG" | sed 's/^  *//; s/   */ /' | head -n 15)
    case "$RES" in "RESULT: OK, 0 change"*) LV=ok; TI="$WHAT: already up to date" ;; "RESULT: OK"*) LV=ok; TI="$WHAT: updated" ;;
      "RESULT: STOPPED"*) LV=warn; TI="$WHAT: update stopped" ;; *) LV=warn; TI="$WHAT: update with problems" ;; esac
    VER=""; if [ "$WHAT" = Remote ]; then V1=$(uline "$TD/version.txt" | tr -cd '0-9A-Za-z.+-')
      if [ "$V0" = "$V1" ]; then VER="Version ${V1:-?}"; else VER="Version ${V0:-?} → ${V1:-?}"; fi; fi
    tv-notify "$LV" "$TI" "$(printf '%s' "${DET:+$DET
}${RES:-No RESULT line: see $LOG on the Pi}${VER:+
$VER}" | mask)"
  else
    tv-notify warn "$WHAT: update failed" "$(page "$P") of $TAG is missing or changed since it was downloaded. Nothing changed. Send /update again."
  fi
}
remote() {
  TVP=$(uline "$TD/tv.txt" | tr -cd '0-9.:'); TV=${TVP%:*}
  if [ -z "$TU" ] || [ -z "$TD" ] || [ -z "$TV" ]; then
    tv-notify warn "Remote: not updated" "No remote installed by pi-all-in-one here (/etc/init.d/tv-remote, tv.txt). Update it by hand."; return
  fi
  # Block 1 needs the TV, and waits for a person at the TV when it does not answer: ask it first, as the remote's user.
  ST=$(su -s /bin/sh "$TU" -c "export HOME=${TD%/*}; adb connect $TVP >/dev/null 2>&1; adb -s $TVP get-state 2>&1" 2>/dev/null 8>&- </dev/null | tail -n 1)
  if [ "$ST" != device ]; then
    tv-notify warn "Remote: not updated" "$(printf '%s' "The TV does not answer (${ST:-no answer}). Turn it on; if it asks \"Allow debugging?\", tick Always allow and choose OK. Then send /update remote again. Nothing changed." | mask)"; return
  fi
  # Block 1 downloads the latest release by itself: it must still be the one the owner confirmed.
  NEW=$(latest)
  if [ "$NEW" != "$TAG" ]; then
    tv-notify warn "Remote: not updated" "The latest release is now ${NEW:-unknown (GitHub not reached)}, not the $TAG you confirmed. Nothing changed. Send /update remote again."; return
  fi
  V0=$(uline "$TD/version.txt" | tr -cd '0-9A-Za-z.+-')
  run remote "$TU" "$TV"
}
case "${1:-} ${2:-}" in
  "prepare remote"|"prepare bot"|"prepare all") prepare "$2" ;;
  "run remote"|"run bot"|"run all")
    # Only what prepare left for this part, within the 2 minutes of its code (the bot checked the code itself).
    PW=""; [ -s "$PD/what" ] && read -r PW TAG PT < "$PD/what"
    if [ "$PW" = "$2" ] && [ $(( $(date +%s) - ${PT:-0} )) -lt 150 ]; then
      rm -f "$PD/what"   # one run per code
      case "$2" in remote) remote ;; bot) run bot ;; all) remote; run bot ;; esac
    else
      tv-notify warn "Update: nothing to run" "No pages wait for this code (too late, or another /update came after it). Nothing changed. Send /update $2 again."
    fi
    rm -f "$PD"/* ;;
  *) tv-notify info "Update what?" "/update remote, /update bot or /update all" ;;
esac
SH

put /etc/init.d/tv-bot <<'SH'
#!/sbin/openrc-run
# The Telegram commands of the TV remote, always on (tv-bot --forever): a reply in a few seconds.
# Outbound long polling only, no port opened. Cron still runs tv-bot every minute as a fallback.
description="Telegram commands of the TV remote"
command=/usr/local/bin/tv-bot
command_args="--forever"
supervisor=supervise-daemon
respawn_delay=10
respawn_max=0
depend() { after net tv-remote; }
SH

put /usr/local/bin/tv-save-state <<'SH'
#!/bin/sh
# tv-save-state : on diskless Alpine, save /etc/tv-alerts and the security stop (stop.txt) with lbu, but only when they
# are the only unsaved changes: never commit something of yours by surprise. Prints OK / PENDING.
command -v lbu >/dev/null 2>&1 || { echo OK; exit 0; }
P=$(lbu status 2>/dev/null)
[ -z "$P" ] && { echo OK; exit 0; }
if [ -z "$(echo "$P" | grep -v -e 'etc/tv-alerts' -e '/stop\.txt$')" ]; then lbu commit -d >/dev/null 2>&1 && { echo OK; exit 0; }; fi
echo PENDING; exit 1
SH

put /usr/local/bin/tv-iphone <<'SH'
#!/bin/sh
# tv-iphone [dd/mm] : remembers the day the iPhone app was imported (today if no date) and answers
# with the day it expires (7 days, free Apple ID). tv-daily reminds you from day 5.
S=/etc/tv-alerts; mkdir -p "$S"; Y=$(date +%Y)
case "${1:-}" in
  '') D=$(date +%s) ;;
  [0-3][0-9]/[01][0-9]) D=$(date -d "$Y-${1#*/}-${1%/*} 12:00" +%s 2>/dev/null) || D=""
    [ -n "$D" ] && [ "$D" -gt "$(date +%s)" ] && D=$(date -d "$((Y - 1))-${1#*/}-${1%/*} 12:00" +%s) ;;
  *) D="" ;;
esac
[ -n "$D" ] || { tv-notify info "Invalid date" "Send /iphone or /iphone 07/12 (day/month)"; exit 1; }
echo "$D" > "$S/iphone"
[ "$(tv-save-state)" = OK ] && KEEP="Saved across restarts too." || KEEP="To keep it after a restart: lbu commit -d (there are other unsaved changes)."
tv-notify ok "iPhone app recorded" "Imported on $(date -d "@$D" +"%d %b"), expires on $(date -d "@$((D + 7 * 86400))" +"%d %b"). You get a reminder 2 days before.
$KEEP"
SH

put /usr/local/bin/tv-daily <<'SH'
#!/bin/sh
# tv-daily : once a day. Reminders before things expire, and new releases.
#  - iPhone app (free Apple ID: 7 days from the import, date set with /iphone): reminder on day 6 and 7
#  - certificate of the remote: reminder 30 days before it ends
#  - the security stop: said again every day while it is on
#  - new stable release of tv-remote (compared with version.txt) and of Free My TV (once per version)
DIR=$(sed -n 's/^directory="\(.*\)"$/\1/p' /etc/init.d/tv-remote 2>/dev/null)
TU=$(sed -n 's/^command_user="\([^:"]*\).*$/\1/p' /etc/init.d/tv-remote 2>/dev/null)
S=/etc/tv-alerts; mkdir -p "$S"; NOW=$(date +%s); CH=0
if [ -s "$S/iphone" ]; then
  DAY=$(( (NOW - $(cat "$S/iphone")) / 86400 )); END=$(date -d "@$(( $(cat "$S/iphone") + 7 * 86400 ))" +"%d %b")
  if [ "$DAY" -ge 7 ]; then tv-notify alert "iPhone app expired" "Expired on $END. Import it again with iloader over the cable, then send /iphone."
  elif [ "$DAY" -ge 5 ]; then tv-notify warn "iPhone app expiring" "Expires on $END. Import it again with iloader over the cable, then send /iphone."; fi
fi
if [ -f "$DIR/cert.pem" ] && ! openssl x509 -in "$DIR/cert.pem" -noout -checkend 2592000 >/dev/null 2>&1; then
  tv-notify warn "Certificate expiring" "The remote's certificate expires within 30 days ($(openssl x509 -in "$DIR/cert.pem" -noout -enddate | cut -d= -f2)). Make a new one with setup.py, then pair the phone again."
fi
[ -e "$DIR/stop.txt" ] && tv-notify warn "The remote is stopped for security" "Since $(date -r "$DIR/stop.txt" +"%d %b, %H:%M"). Nothing is sent to the TV. Once the fix is installed: /reopen"
latest() { curl -sS -m 20 "https://api.github.com/repos/$1/releases/latest" 2>/dev/null | jq -r 'select(.tag_name) | "\(.tag_name)\t\(.html_url)"'; }
V=$([ -n "$TU" ] && su -s /bin/sh "$TU" -c "head -n 1 '$DIR/version.txt'" 2>/dev/null </dev/null | cut -c1-40 | tr -cd '0-9A-Za-z.+-')   # as the remote's user
R=$(latest sga95/tv-remote); TAG=$(echo "$R" | cut -f1); URL=$(echo "$R" | cut -f2)
if [ -n "$TAG" ] && [ -n "$V" ] && [ "${TAG#v}" != "${V#v}" ] && [ "$(cat "$S/seen-tv-remote" 2>/dev/null)" != "$TAG" ]; then
  tv-notify info "New version of the remote: ${TAG#v}" "The Pi runs $V. Send /update remote (the TV must be on), or run Block 1 of pi-all-in-one." "📦 Open the release" "$URL" && { echo "$TAG" > "$S/seen-tv-remote"; CH=1; }
fi
R=$(latest simbasjungles/free-my-tv); TAG=$(echo "$R" | cut -f1); URL=$(echo "$R" | cut -f2)
if [ -n "$TAG" ]; then
  OLD=$(cat "$S/seen-free-my-tv" 2>/dev/null)
  if [ -z "$OLD" ]; then echo "$TAG" > "$S/seen-free-my-tv"; CH=1   # first run: remember, do not announce
  elif [ "$OLD" != "$TAG" ]; then
    tv-notify info "New version of Free My TV: ${TAG#v}" "Before: ${OLD#v}. Read the notes before updating the TV." "📦 Open the release" "$URL" && { echo "$TAG" > "$S/seen-free-my-tv"; CH=1; }
  fi
fi
[ "$CH" = 1 ] && tv-save-state >/dev/null
exit 0
SH

CR=/etc/crontabs/root; LINE='*/2 * * * * /usr/local/bin/tv-remote-watch'
grep -qF "$LINE" "$CR" 2>/dev/null && ok "cron runs the watch every 2 minutes" || { echo "$LINE" >> "$CR"; changed "cron line added to $CR"; }
LINE2='* * * * * /usr/local/bin/tv-bot'
grep -qF "$LINE2" "$CR" 2>/dev/null && ok "cron runs the bot every minute (fallback for the service)" || { echo "$LINE2" >> "$CR"; changed "bot cron line added to $CR"; }
LINE3='7 9 * * * /usr/local/bin/tv-daily'
grep -qF "$LINE3" "$CR" 2>/dev/null && ok "cron runs the daily check at 09:07" || { echo "$LINE3" >> "$CR"; changed "daily cron line added to $CR"; }
TU=$(sed -n 's/^command_user="\([^:"]*\).*$/\1/p' /etc/init.d/tv-remote 2>/dev/null)
TD=$(sed -n 's/^directory="\(.*\)"$/\1/p' /etc/init.d/tv-remote 2>/dev/null)
if [ -z "$TU" ] || [ ! -d "$TD" ]; then problem "/etc/init.d/tv-remote has no command_user or directory: security alerts left off"
elif [ -L "$TD/alerts.txt" ]; then ok "security records link in place ($TD/alerts.txt -> /run/tv-remote/alerts.txt)"
elif [ -e "$TD/alerts.txt" ]; then problem "$TD/alerts.txt exists and is not a link: kept. Remove it yourself to turn security alerts on"
else ln -s /run/tv-remote/alerts.txt "$TD/alerts.txt" && chown -h "$TU:$TU" "$TD/alerts.txt" && changed "security records link created ($TD/alerts.txt -> /run/tv-remote/alerts.txt)"; fi
[ -d /etc/tv-alerts ] && ok "/etc/tv-alerts exists" || { mkdir -p /etc/tv-alerts; changed "/etc/tv-alerts created (reminder and release state)"; }
. "$ENV"
tg() { TGM=$1; shift; printf 'url = "https://api.telegram.org/bot%s/%s"\n' "$TELEGRAM_BOT_TOKEN" "$TGM" | curl -sS -m 15 -K - "$@"; }   # token never on a command line
MENU='{"commands":[{"command":"status","description":"The remote and the Pi"},{"command":"pi","description":"Pi health: temperature, CPU, memory, disk"},{"command":"iphone","description":"iPhone app imported today (or /iphone dd/mm)"},{"command":"update","description":"remote, bot or all: update from GitHub (asks for a code)"},{"command":"stop","description":"Security stop: nothing is sent to the TV (asks for a code)"},{"command":"reopen","description":"End the security stop (asks for a code)"},{"command":"reboot","description":"Restart the Pi (asks for a code)"},{"command":"shutdown","description":"Shut the Pi down (asks for a code)"},{"command":"help","description":"Commands"}]}'
if [ "$(tg getMyCommands 2>/dev/null | jq -c '[.result[]?|.command,.description]' 2>/dev/null)" = "$(echo "$MENU" | jq -c '[.commands[]|.command,.description]')" ]; then ok "bot menu up to date"
elif tg setMyCommands -H 'Content-Type: application/json' -d "$MENU" 2>/dev/null | grep -q '"ok":true'; then changed "bot menu set: /status, /pi, /iphone, /update, /stop, /reopen, /reboot, /shutdown, /help"
else problem "could not set the bot menu (Telegram not reached?): run this block again later"; fi
rc-update show default 2>/dev/null | grep -q '^ *tv-bot ' && ok "bot service starts at boot" || { rc-update add tv-bot default >/dev/null; changed "bot service added to the default runlevel"; }
if ! rc-service tv-bot status >/dev/null 2>&1; then
  rc-service tv-bot start >/dev/null 2>&1 && changed "bot service started: replies in seconds" || problem "bot service did not start (rc-service tv-bot start): cron still answers within a minute"
elif [ "$OLDBOT" != "$(cat /usr/local/bin/tv-bot /etc/init.d/tv-bot 2>/dev/null | cksum)" ]; then
  rc-service tv-bot restart >/dev/null 2>&1 && changed "bot service restarted with the new version" || problem "bot service did not restart: rc-service tv-bot restart"
else ok "bot service running"; fi
rc-update show default 2>/dev/null | grep -q '^ *crond ' && ok "crond starts at boot" || { rc-update add crond default >/dev/null; changed "crond added to the default runlevel"; }
rc-service crond status >/dev/null 2>&1 && ok "crond is running" || { rc-service crond start >/dev/null 2>&1 && changed "crond started" || problem "crond did not start: rc-service crond start"; }

if command -v lbu >/dev/null 2>&1; then
  for f in "$ENV" /usr/local/bin/tv-notify /usr/local/bin/tv-remote-watch /usr/local/bin/tv-status /usr/local/bin/tv-bot /usr/local/bin/tv-save-state /usr/local/bin/tv-iphone /usr/local/bin/tv-daily /usr/local/bin/tv-pi /usr/local/bin/tv-verify /usr/local/bin/tv-update /etc/init.d/tv-bot /etc/tv-alerts "$CR"; do
    if lbu include -l 2>/dev/null | grep -q "${f#/}"; then ok "$f is in the saved paths"
    else lbu include "$f"; changed "$f added to the saved paths"; fi
  done
  if [ -z "$(lbu status 2>/dev/null)" ]; then ok "nothing unsaved"
  else lbu commit -d && changed "saved with lbu commit -d"; [ -z "$(lbu status 2>/dev/null)" ] || problem "lbu status still lists files: run lbu status"; fi
fi
if [ "$P" = 0 ]; then echo "RESULT: OK, $N change(s), 0 problem(s)"; else echo "RESULT: DONE WITH $P PROBLEM(S), $N change(s): fix the PROBLEM lines, then run again"; fi
TV_ALERTS
sh "$F"; rm -f "$F"
```

Expect on the first run: `CHANGED` lines and `RESULT: OK, <n> change(s), 0 problem(s)`. On the second: `RESULT: OK, 0 change(s), 0 problem(s)`.

## Step 3. Test

```sh
tv-notify info "Test from the Pi" "If you can read this, the alerts work." && echo "TEST: sent" || echo "TEST: not sent (exit $?: 1 = Telegram not reached or wrong token/chat id, 2 = config missing)"
```

Expect: `TEST: sent`, and the message on your phone. Within two minutes you also get "TV Remote watch active" once, the first run of the watch. After a real restart the first message is "Pi restarted" instead (the Pi has been up for less than 15 minutes). Messages are small cards: bold title, host and time, details in a quote.

Then write `/status` to the bot (it is also in the bot's `/` menu). Within a few seconds you get a card such as:

```
✅ All good
my-pi · 10 Dec, 10:20
  ✅ Service running
  ✅ Port 8765 listening
  ✅ Network and router ok
  ✅ Address matches the certificate
  ✅ TV on the network
  Version 2.1.3 · certificate until 18 Nov 2027
  Pi up 4 d 10 h · 48 °C · 7310 MB free
```

`/pi` answers with a card such as (a line shows only where the Pi has it: no fan, no Wi-Fi line on a wired Pi):

```
✅ Pi healthy
my-pi · 10 Dec, 10:40
  ✅ CPU at 56 °C
  ✅ CPU use 3%
      load 0.12 0.08 0.05 on 4 cores · 1500/2400 MHz
  ✅ Memory: 7617 MB free of 7930
  ✅ Disk 4% used (3800 MB free)
  ✅ Power ok, never slowed down since boot
  🌀 Fan at 2900 rpm
  📶 Wi-Fi -55 dBm: good
  Up 4 d 10 h · 112 processes
```

Thresholds: CPU 70 °C hot, 80 °C the Pi slows down; CPU use 90%; free memory under 10%; a disk 90% full; under-voltage or slow-down now or since boot (from `vcgencmd get_throttled` or the firmware's `get_throttled` file); Wi-Fi under -70 dBm. Any of these turns the card to a warning.

`/reboot`: the bot answers "Reboot the Pi? Send /reboot 4821 within 2 minutes"; send exactly that, and the Pi restarts ("Pi restarted" comes back in 1-2 minutes). `/shutdown` works the same way; switch the Pi on again at its power.

`/stop`: the bot answers "Stop the remote for security? Send /stop 4821 within 2 minutes"; send exactly that, and the remote's page becomes the service page and nothing is sent to the TV, also after a restart. `/status` shows it and a message repeats it every day. `/reopen` ends it the same way.

`/update remote` (with the TV on): the bot answers "Update remote to v3.0.1?" with `pi-all-in-one.md  SHA-256 ` and its first 12 characters, the version installed now and "Send /update remote 4821 within 2 minutes"; send exactly that, and "Remote: updated" follows with the `CHANGED` lines and the versions. `/update bot` and `/update all` work the same way.

After you import the iPhone app with iloader, write `/iphone` (or `/iphone 07/12` for an earlier day): the bot answers with the day it expires and reminds you two days before.

To see an alert for real: `rc-service tv-remote stop`, wait up to two minutes for "TV Remote not answering", then `rc-service tv-remote start` and wait for "TV Remote back online".

## Step 4 (optional). HUMAN: accept only signed releases

For who holds the key that signs the releases ([Publishing a release](../releasing.md), step 5). Without this step everything works as before, and the card of `/update` says "Signature: not checked, this Pi has no key."

**The public key is put here by hand, never by an update**: a key that comes from the same place as the release proves nothing. As root, from the computer where the key is (`ssh`), with the line of `release-key.pub` between the quotes:

```sh
command -v ssh-keygen >/dev/null || apk add openssh-keygen
echo '<THE LINE OF release-key.pub>' > /etc/tv-alerts/release-keys
ssh-keygen -lf /etc/tv-alerts/release-keys
command -v lbu >/dev/null && lbu commit -d
```

Expect: `256 SHA256:... (ED25519)`, the same letters that `ssh-keygen -lf release-key.pub` prints on that computer. Then send `/update remote`: the card must say "Signature good: release 3.6.0 is signed with a key of this Pi." (your number). `lbu commit -d` matters on diskless Alpine: without it the file is gone at the next start, and signatures are no longer asked. The card says so.

What changes: `/update` downloads the zip of the release and its signature (`tv-remote-<version>.zip.sig`), checks it with `ssh-keygen -Y verify`, checks that the zip says it is that very version, and takes the pages it runs out of that zip. Block 1 checks its own download again. Whatever does not match runs nothing and changes nothing: the remote goes on as it is.

| The card says | What it means | What to do |
| --- | --- | --- |
| `Release v3.6.0 is not signed yet` | published, and the signature is not there | sign it (step 5 of [Publishing a release](../releasing.md)), then send `/update` again |
| `THE SIGNATURE OF RELEASE 3.6.0 IS NOT GOOD` | the zip was changed after it was signed, or another key signed it | do not install it. Look at the release and at who published it. If you changed the key, see below |
| `The signed zip is not version 3.6.0` | an old signed release under a new number | the same |
| `Cannot check the signature` | `ssh-keygen` or the key is missing on the Pi | do what the line says |

- **Go back to before:** `rm /etc/tv-alerts/release-keys`, then `lbu commit -d`. No signature is asked any more. Nothing else changes.
- **A new key:** add its line to the file, under the old one. Take the old line away after the first release signed with the new key.
- **The key is lost:** nothing is locked. Make another one and put its line here the same way: who is root on the Pi decides, not the key.
- What it does not stop: a harmful change that the owner signs without looking, somebody who has the key and its passphrase, and GitHub hiding a new release. The blocks of [Guided](pi-guided.md) and [Step by step](pi-step-by-step.md) do not check the signature.

## Remove

`rc-service tv-bot stop; rc-update del tv-bot default`, `sed -i '\#/usr/local/bin/tv-remote-watch#d; \#/usr/local/bin/tv-bot#d; \#/usr/local/bin/tv-daily#d' /etc/crontabs/root`, then `rm /etc/init.d/tv-bot /usr/local/bin/tv-notify /usr/local/bin/tv-remote-watch /usr/local/bin/tv-status /usr/local/bin/tv-bot /usr/local/bin/tv-pi /usr/local/bin/tv-verify /usr/local/bin/tv-update /usr/local/bin/tv-save-state /usr/local/bin/tv-iphone /usr/local/bin/tv-daily` and `rm -r /etc/tv-alerts` and, on diskless, `lbu exclude` the same paths and `lbu commit -d`. The token stays in `/etc/telegram-notify.env` until you delete it.
