# Raspberry Pi: Telegram alerts

Optional. The Pi sends you a Telegram message when the remote stops answering, when the Pi loses the network, when its address no longer matches the certificate (the phone cannot connect), when it comes back, and when the Pi has just started (a restart you did not ask for usually means a power cut). You can also write `/status` to the bot and get a status card back within seconds. Read the prompt and the rules in [README.md](README.md) first; the output lines are the same as in [All in one](pi-all-in-one.md) (`OK`, `CHANGED`, `PROBLEM`, `STOP`, `RESULT`).

What you need: a Telegram bot made with @BotFather (its token) and your chat id (write to the bot once, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser and read `"chat":{"id":...}`).

What it does not do: it never restarts the remote (the service's `supervise-daemon` already does), never reads or sends a secret or a page link, never touches the firewall or the network settings. It reads `cert.pem` (the public certificate, for its address and end date), `version.txt`, and the TV address in `tv.txt` only to ping the TV. The only data it sends to Telegram: the Pi's host name, yes/no for each check, the version, dates, uptime, temperature and free memory. No address leaves the Pi.

Commands: the Pi asks Telegram for new messages (long polling, outbound only); nothing reaches the Pi from outside and no port is opened. Messages from any chat other than `TELEGRAM_CHAT_ID` are ignored without an answer, and so are messages older than 5 minutes. The only commands are `/status` and `/help`: none of them changes anything.

Limit: the Pi watches itself. If it is switched off or frozen it cannot write; you learn it from the "Pi started" message when it comes back. Noticing a dead Pi from outside needs a heartbeat service on the internet, which this setup does not use.

## Step 1. HUMAN: save the token and chat id on the Pi

As root. The token is typed without being shown and never reaches the shell history.

```sh
umask 077; stty -echo; printf 'Bot token: '; read -r T; stty echo; echo; printf 'Chat id: '; read -r C
printf 'TELEGRAM_BOT_TOKEN=%s\nTELEGRAM_CHAT_ID=%s\n' "$T" "$C" > /etc/telegram-notify.env; unset T C
ls -l /etc/telegram-notify.env
```

Expect: `-rw-------    1 root     root` in front of `/etc/telegram-notify.env`. Never `cat` this file to an agent.

## Step 2. Install the alerts

Runs as root. Idempotent: a second run must end with `RESULT: OK, 0 change(s), 0 problem(s)`.

```sh
cat > /tmp/tv-alerts-install.sh <<'EOF'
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

put() { # $1 = path; the file content comes on stdin
  T=$(mktemp); cat > "$T"
  if [ -f "$1" ] && cmp -s "$T" "$1"; then rm -f "$T"; ok "$1 up to date"
  else install -m 0755 "$T" "$1"; rm -f "$T"; changed "$1 written"; fi
}

put /usr/local/bin/tv-notify <<'SH'
#!/bin/sh
# tv-notify <alert|warn|info|ok> <title> [details]  : one Telegram card (bold title, host and time,
# quoted details). Exit 0 sent, 1 not sent, 2 no config.
. /etc/telegram-notify.env 2>/dev/null
L=${1:-info}; T=${2:-}; DT=${3:-}
[ -n "${TELEGRAM_BOT_TOKEN:-}" ] && [ -n "${TELEGRAM_CHAT_ID:-}" ] && [ -n "$T" ] || exit 2
case "$L" in alert) I="🚨"; S=false;; warn) I="⚠️"; S=false;; ok) I="✅"; S=true;; *) I="📺"; S=true;; esac
esc() { printf '%s' "$1" | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g'; }
MSG="$I <b>$(esc "$T")</b>
<i>$(esc "$(hostname)") · $(date +'%d/%m, %H:%M')</i>"
[ -n "$DT" ] && MSG="$MSG

<blockquote>$(esc "$DT")</blockquote>"
URL="https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage"
if command -v curl >/dev/null 2>&1; then
  OUT=$(curl -sS -m 15 --data-urlencode "chat_id=$TELEGRAM_CHAT_ID" --data-urlencode "text=$MSG" -d "parse_mode=HTML" -d "disable_notification=$S" "$URL" 2>/dev/null)
else
  ENC=$(printf '%s' "$MSG" | od -An -tx1 | tr -d ' \n' | sed 's/../%&/g')
  OUT=$(wget -qO- -T 15 --post-data "chat_id=$TELEGRAM_CHAT_ID&parse_mode=HTML&disable_notification=$S&text=$ENC" "$URL" 2>/dev/null)
fi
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
  if [ "$UP" -lt 900 ]; then tv-notify warn "Pi riavviato" "Acceso da $((UP / 60)) min. Se non l'hai riavviato tu, forse è mancata la corrente." && echo "$NOW" > "$D/boot"
  else tv-notify info "Controllo del TV Remote attivo" "Pi acceso da $((UP / 86400)) giorni e $((UP % 86400 / 3600)) ore. Controllo ogni 2 minuti." && echo "$NOW" > "$D/boot"; fi
fi
# 2. checks, first failure wins
WHY=""
GW=$(ip route 2>/dev/null | awk '/^default/ {print $3; exit}')
if [ -z "$GW" ]; then WHY="rete: nessuna rotta, Wi-Fi giù?"
elif ! ping -c1 -W3 "$GW" >/dev/null 2>&1; then WHY="rete: il router $GW non risponde"
elif ! rc-service tv-remote status >/dev/null 2>&1; then WHY="servizio tv-remote fermo (rc-service tv-remote status)"
elif ! netstat -ltn 2>/dev/null | grep -q ':8765 '; then WHY="nessuno ascolta sulla porta 8765"
else
  DIR=$(sed -n 's/^directory="\(.*\)"$/\1/p' /etc/init.d/tv-remote 2>/dev/null)
  CERT=$(openssl x509 -in "$DIR/cert.pem" -noout -ext subjectAltName 2>/dev/null | grep -o 'IP Address:[0-9.]*' | cut -d: -f2)
  [ -z "$CERT" ] || ip -4 -o addr show scope global | grep -q " $CERT/" || WHY="il Pi ha cambiato indirizzo e il certificato non vale più: il telefono non si collega. Rimedio nel doctor di pi-all-in-one"
fi
STATE=$(cat "$D/state" 2>/dev/null)   # empty = up, else "<since> <reason>"
PEND=$(cat "$D/pending" 2>/dev/null)  # a message still to send
if [ -n "$WHY" ] && [ -z "$STATE" ]; then
  echo "$NOW $WHY" > "$D/state"; PEND="alert|TV Remote non risponde|Dalle $(hm "$NOW")
Causa: $WHY"
elif [ -z "$WHY" ] && [ -n "$STATE" ]; then
  SINCE=${STATE%% *}; rm -f "$D/state"
  PEND="ok|TV Remote di nuovo online|Giù dalle $(hm "$SINCE") per $(mins "$SINCE") min
Causa: ${STATE#* }"
fi
if [ -n "$PEND" ]; then
  PL=${PEND%%|*}; PR=${PEND#*|}
  if tv-notify "$PL" "${PR%%|*}" "${PR#*|}"; then rm -f "$D/pending"; else echo "$PEND" > "$D/pending"; fi
fi
exit 0
SH

put /usr/local/bin/tv-status <<'SH'
#!/bin/sh
# tv-status : sends the owner a status card of the TV remote and the Pi. Read only.
# Sends no address, secret or link: only yes/no, versions, dates and counters.
DIR=$(sed -n 's/^directory="\(.*\)"$/\1/p' /etc/init.d/tv-remote 2>/dev/null)
W=${TV_WATCH_DIR:-/run/tv-remote-watch}
yes() { echo "✅ $1"; }
no()  { echo "❌ $1"; }
L=$(
  rc-service tv-remote status >/dev/null 2>&1 && yes "Servizio attivo" || no "Servizio fermo"
  netstat -ltn 2>/dev/null | grep -q ':8765 ' && yes "Porta 8765 in ascolto" || no "Porta 8765 chiusa"
  GW=$(ip route 2>/dev/null | awk '/^default/ {print $3; exit}')
  [ -n "$GW" ] && ping -c1 -W3 "$GW" >/dev/null 2>&1 && yes "Rete e router ok" || no "Rete giù o router muto"
  CERT=$(openssl x509 -in "$DIR/cert.pem" -noout -ext subjectAltName 2>/dev/null | grep -o 'IP Address:[0-9.]*' | cut -d: -f2)
  if [ -z "$CERT" ]; then no "Certificato non trovato"
  elif ip -4 -o addr show scope global | grep -q " $CERT/"; then yes "Indirizzo uguale al certificato"
  else no "Indirizzo cambiato: il telefono non si collega"; fi
  TV=$(cut -d: -f1 "$DIR/tv.txt" 2>/dev/null)
  [ -n "$TV" ] && ping -c1 -W3 "$TV" >/dev/null 2>&1 && yes "TV raggiungibile" || no "TV non risponde (spenta o fuori rete)"
)
BAD=$(printf "%s\n" "$L" | grep -c "❌")
V=$(cat "$DIR/version.txt" 2>/dev/null); V=${V:-?}
EXP=$(openssl x509 -in "$DIR/cert.pem" -noout -enddate 2>/dev/null | cut -d= -f2)
[ -n "$EXP" ] && EXP=$(date -d "$(echo "$EXP" | sed 's/ GMT$//')" +%d/%m/%Y 2>/dev/null || echo "$EXP")
UP=$(cut -d. -f1 /proc/uptime); T=$(cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null)
MEM=$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)
OPEN=$(cat "$W/state" 2>/dev/null)
INFO="Versione $V · certificato fino al ${EXP:-?}
Pi acceso da $((UP / 86400)) g $((UP % 86400 / 3600)) h · ${T:+$((T / 1000)) °C · }$MEM MB liberi${OPEN:+
Avviso aperto dalle $(date -d "@${OPEN%% *}" +%H:%M): ${OPEN#* }}"
if [ "$BAD" = 0 ]; then tv-notify ok "Tutto ok" "$L
$INFO"; else tv-notify warn "$BAD controlli non vanno" "$L
$INFO"; fi
SH

put /usr/local/bin/tv-bot <<'SH'
#!/bin/sh
# tv-bot : answers the owner's commands on Telegram. Run by cron every minute; it waits for
# messages for about 50 s (long polling), so a reply comes within seconds. Outbound only: the Pi
# asks Telegram, nothing reaches the Pi from outside. Any chat but TELEGRAM_CHAT_ID is ignored.
exec 9>/run/tv-bot.lock; flock -n 9 || exit 0
. /etc/telegram-notify.env 2>/dev/null
[ -n "${TELEGRAM_BOT_TOKEN:-}" ] && [ -n "${TELEGRAM_CHAT_ID:-}" ] || exit 2
W=${TV_WATCH_DIR:-/run/tv-remote-watch}; mkdir -p "$W"
B="https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}"; END=$(( $(date +%s) + 50 ))
while [ "$(date +%s)" -lt "$END" ]; do
  OFF=$(cat "$W/offset" 2>/dev/null || echo 0)
  WAIT=$(( END - $(date +%s) )); [ "$WAIT" -gt 0 ] || break
  R=$(curl -sS -m $((WAIT + 10)) "$B/getUpdates?offset=$OFF&timeout=$WAIT&allowed_updates=%5B%22message%22%5D" 2>/dev/null) || { sleep 5; continue; }
  NOW=$(date +%s)
  echo "$R" | jq -r --arg c "$TELEGRAM_CHAT_ID" '.result[]? | [.update_id, ((.message.chat.id // 0 | tostring) == $c), (.message.date // 0), ((.message.text // "") | split(" ")[0] | split("@")[0])] | @tsv' |
  while IFS="$(printf '\t')" read -r id mine when cmd; do
    echo $((id + 1)) > "$W/offset"
    [ "$mine" = true ] || continue                # someone else: ignored, no answer
    [ $((NOW - when)) -lt 300 ] || continue       # older than 5 minutes (Pi was off): ignored
    case "$cmd" in
      /status) tv-status ;;
      /start|/help) tv-notify info "Comandi" "/status  stato del telecomando e del Pi" ;;
      *) tv-notify info "Comando sconosciuto" "Scrivi /status oppure /help" ;;
    esac
  done
done
exit 0
SH

CR=/etc/crontabs/root; LINE='*/2 * * * * /usr/local/bin/tv-remote-watch'
grep -qF "$LINE" "$CR" 2>/dev/null && ok "cron runs the watch every 2 minutes" || { echo "$LINE" >> "$CR"; changed "cron line added to $CR"; }
LINE2='* * * * * /usr/local/bin/tv-bot'
grep -qF "$LINE2" "$CR" 2>/dev/null && ok "cron runs the bot every minute" || { echo "$LINE2" >> "$CR"; changed "bot cron line added to $CR"; }
. "$ENV"
if curl -sS -m 15 "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/getMyCommands" 2>/dev/null | grep -q '"command":"status"'; then ok "bot menu has /status"
elif curl -sS -m 15 -H 'Content-Type: application/json' -d '{"commands":[{"command":"status","description":"Stato del telecomando e del Pi"},{"command":"help","description":"Comandi"}]}' "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/setMyCommands" 2>/dev/null | grep -q '"ok":true'; then changed "bot menu set: /status, /help"
else problem "could not set the bot menu (Telegram not reached?): run this block again later"; fi
rc-update show default 2>/dev/null | grep -q '^ *crond ' && ok "crond starts at boot" || { rc-update add crond default >/dev/null; changed "crond added to the default runlevel"; }
rc-service crond status >/dev/null 2>&1 && ok "crond is running" || { rc-service crond start >/dev/null 2>&1 && changed "crond started" || problem "crond did not start: rc-service crond start"; }

if command -v lbu >/dev/null 2>&1; then
  for f in "$ENV" /usr/local/bin/tv-notify /usr/local/bin/tv-remote-watch /usr/local/bin/tv-status /usr/local/bin/tv-bot "$CR"; do
    if lbu include -l 2>/dev/null | grep -q "${f#/}"; then ok "$f is in the saved paths"
    else lbu include "$f"; changed "$f added to the saved paths"; fi
  done
  if [ -z "$(lbu status 2>/dev/null)" ]; then ok "nothing unsaved"
  else lbu commit -d && changed "saved with lbu commit -d"; [ -z "$(lbu status 2>/dev/null)" ] || problem "lbu status still lists files: run lbu status"; fi
fi
if [ "$P" = 0 ]; then echo "RESULT: OK, $N change(s), 0 problem(s)"; else echo "RESULT: DONE WITH $P PROBLEM(S), $N change(s): fix the PROBLEM lines, then run again"; fi
EOF
sh /tmp/tv-alerts-install.sh
```

Expect on the first run: `CHANGED` lines and `RESULT: OK, <n> change(s), 0 problem(s)`. On the second: `RESULT: OK, 0 change(s), 0 problem(s)`.

## Step 3. Test

```sh
tv-notify info "Prova dal Pi" "Se leggi questo, gli avvisi funzionano." && echo "TEST: sent" || echo "TEST: not sent (exit $?: 1 = Telegram not reached or wrong token/chat id, 2 = config missing)"
```

Expect: `TEST: sent`, and the message on your phone. Within two minutes you also get "Controllo del TV Remote attivo" once, the first run of the watch. After a real restart the first message is "Pi riavviato" instead (the Pi has been up for less than 15 minutes). Messages are small cards: bold title, host and time, details in a quote.

Then write `/status` to the bot (it is also in the bot's `/` menu). Within a few seconds you get a card such as:

```
✅ Tutto ok
pi5 · 10/12, 01:20
  ✅ Servizio attivo
  ✅ Porta 8765 in ascolto
  ✅ Rete e router ok
  ✅ Indirizzo uguale al certificato
  ✅ TV raggiungibile
  Versione 2.1.2 · certificato fino al 18/11/2036
  Pi acceso da 4 g 10 h · 48 °C · 7310 MB liberi
```

To see an alert for real: `rc-service tv-remote stop`, wait up to two minutes for "TV Remote non risponde", then `rc-service tv-remote start` and wait for "di nuovo online".

## Remove

`sed -i '\#/usr/local/bin/tv-remote-watch#d; \#/usr/local/bin/tv-bot#d' /etc/crontabs/root`, then `rm /usr/local/bin/tv-notify /usr/local/bin/tv-remote-watch /usr/local/bin/tv-status /usr/local/bin/tv-bot` and, on diskless, `lbu exclude` the same paths and `lbu commit -d`. The token stays in `/etc/telegram-notify.env` until you delete it.
