# Raspberry Pi: Telegram alerts

Optional. The Pi sends you a Telegram message when the remote stops answering, when the Pi loses the network, when its address no longer matches the certificate (the phone cannot connect), when it comes back, and when the Pi has just started (a restart you did not ask for usually means a power cut). You can also write `/status` to the bot and get a status card back within seconds. It also forwards the remote's own security records (wrong secrets and lockouts, a phone or app paired, an outbound connection, a setting the TV changed by itself) within two minutes; this needs a remote newer than 2.1.2, which writes them to `alerts.txt` (when and what, never who). Once a day (09:07) it reminds you before the iPhone app (free Apple ID, 7 days) or the remote's certificate expires, and tells you about a new release of the remote or of Free My TV. Read the prompt and the rules in [README.md](README.md) first; the output lines are the same as in [All in one](pi-all-in-one.md) (`OK`, `CHANGED`, `PROBLEM`, `STOP`, `RESULT`).

What you need: a Telegram bot made with @BotFather (its token) and your chat id (write to the bot once, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser and read `"chat":{"id":...}`).

What it does not do: it never restarts the remote (the service's `supervise-daemon` already does), never reads or sends a secret or a page link, never touches the firewall or the network settings. It reads `cert.pem` (the public certificate, for its address and end date), `version.txt`, and the TV address in `tv.txt` only to ping the TV. The only data it sends to Telegram: the Pi's host name, yes/no for each check, the version, dates, uptime, temperature and free memory. No address leaves the Pi.

Commands: the Pi asks Telegram for new messages (long polling, outbound only); nothing reaches the Pi from outside and no port is opened. Messages from any chat other than `TELEGRAM_CHAT_ID` are ignored without an answer, and so are messages older than 5 minutes. The commands are `/status`, `/iphone` and `/help`. `/iphone` (or `/iphone dd/mm`) only records the day you imported the iPhone app, in `/etc/tv-alerts/iphone`; nothing else changes anything. State under `/etc/tv-alerts` is saved with `lbu commit -d` only when it is the only unsaved change on the Pi, so a change of yours is never committed by surprise. Release checks ask the public GitHub API, without a token.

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
# tv-notify <alert|warn|info|ok> <title> [details] [button text] [button https url] : one Telegram
# card (bold title, host and time, quoted details, optional link button). Exit 0 sent, 1 not sent, 2 no config.
. /etc/telegram-notify.env 2>/dev/null
L=${1:-info}; T=${2:-}; DT=${3:-}; BT=${4:-}; BU=${5:-}
KB=""; case "$BU" in https://*) case "$BU$BT" in *'"'*|*'\'*) ;; *) KB="{\"inline_keyboard\":[[{\"text\":\"$BT\",\"url\":\"$BU\"}]]}";; esac;; esac
[ -n "${TELEGRAM_BOT_TOKEN:-}" ] && [ -n "${TELEGRAM_CHAT_ID:-}" ] && [ -n "$T" ] || exit 2
case "$L" in alert) I="🚨"; S=false;; warn) I="⚠️"; S=false;; ok) I="✅"; S=true;; *) I="📺"; S=true;; esac
esc() { printf '%s' "$1" | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g'; }
MSG="$I <b>$(esc "$T")</b>
<i>$(esc "$(hostname)") · $(date +'%d/%m, %H:%M')</i>"
[ -n "$DT" ] && MSG="$MSG

<blockquote>$(esc "$DT")</blockquote>"
URL="https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage"
if command -v curl >/dev/null 2>&1; then
  OUT=$(curl -sS -m 15 --data-urlencode "chat_id=$TELEGRAM_CHAT_ID" --data-urlencode "text=$MSG" -d "parse_mode=HTML" -d "disable_notification=$S" ${KB:+--data-urlencode "reply_markup=$KB"} "$URL" 2>/dev/null)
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
    tv-notify "$LV" "Sicurezza: $N eventi dal telecomando" "$NEW${N:+
Dettagli nel pannello del proprietario.}" && echo "$SZ" > "$D/alerts-off"
  else echo "$SZ" > "$D/alerts-off"; fi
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
IPH=$(cat /etc/tv-alerts/iphone 2>/dev/null); [ -n "$IPH" ] && IPH="
App iPhone valida fino al $(date -d "@$((IPH + 7 * 86400))" +%d/%m)"
INFO="Versione $V · certificato fino al ${EXP:-?}
Pi acceso da $((UP / 86400)) g $((UP % 86400 / 3600)) h · ${T:+$((T / 1000)) °C · }$MEM MB liberi$IPH${OPEN:+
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
  echo "$R" | jq -r --arg c "$TELEGRAM_CHAT_ID" '.result[]? | [.update_id, ((.message.chat.id // 0 | tostring) == $c), (.message.date // 0), ((.message.text // "") | split(" ")[0] | split("@")[0]), ((.message.text // "") | split(" ")[1] // "")] | @tsv' |
  while IFS="$(printf '\t')" read -r id mine when cmd arg; do
    echo $((id + 1)) > "$W/offset"
    [ "$mine" = true ] || continue                # someone else: ignored, no answer
    [ $((NOW - when)) -lt 300 ] || continue       # older than 5 minutes (Pi was off): ignored
    case "$cmd" in
      /status) tv-status ;;
      /iphone) tv-iphone "$arg" ;;
      /start|/help) tv-notify info "Comandi" "/status  stato del telecomando e del Pi
/iphone  app iPhone reimportata oggi (o /iphone gg/mm): promemoria prima dei 7 giorni" ;;
      *) tv-notify info "Comando sconosciuto" "Scrivi /status oppure /help" ;;
    esac
  done
done
exit 0
SH

put /usr/local/bin/tv-save-state <<'SH'
#!/bin/sh
# tv-save-state : on diskless Alpine, save /etc/tv-alerts with lbu, but only when it is the only
# unsaved change: never commit something of yours by surprise. Prints OK / PENDING.
command -v lbu >/dev/null 2>&1 || { echo OK; exit 0; }
P=$(lbu status 2>/dev/null)
[ -z "$P" ] && { echo OK; exit 0; }
if [ -z "$(echo "$P" | grep -v 'etc/tv-alerts')" ]; then lbu commit -d >/dev/null 2>&1 && { echo OK; exit 0; }; fi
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
[ -n "$D" ] || { tv-notify info "Data non valida" "Scrivi /iphone oppure /iphone 07/12"; exit 1; }
echo "$D" > "$S/iphone"
[ "$(tv-save-state)" = OK ] && KEEP="Salvato anche per i riavvii." || KEEP="Per tenerlo dopo un riavvio: lbu commit -d (ci sono altre modifiche non salvate)."
tv-notify ok "App iPhone registrata" "Importata il $(date -d "@$D" +%d/%m), scade il $(date -d "@$((D + 7 * 86400))" +%d/%m). Ti avviso 2 giorni prima.
$KEEP"
SH

put /usr/local/bin/tv-daily <<'SH'
#!/bin/sh
# tv-daily : once a day. Reminders before things expire, and new releases.
#  - iPhone app (free Apple ID: 7 days from the import, date set with /iphone): reminder on day 6 and 7
#  - certificate of the remote: reminder 30 days before it ends
#  - new stable release of tv-remote (compared with version.txt) and of Free My TV (once per version)
DIR=$(sed -n 's/^directory="\(.*\)"$/\1/p' /etc/init.d/tv-remote 2>/dev/null)
S=/etc/tv-alerts; mkdir -p "$S"; NOW=$(date +%s); CH=0
if [ -s "$S/iphone" ]; then
  DAY=$(( (NOW - $(cat "$S/iphone")) / 86400 )); END=$(date -d "@$(( $(cat "$S/iphone") + 7 * 86400 ))" +%d/%m)
  if [ "$DAY" -ge 7 ]; then tv-notify alert "App iPhone scaduta" "Scaduta il $END. Reimportala con iloader via cavo, poi scrivi /iphone."
  elif [ "$DAY" -ge 5 ]; then tv-notify warn "App iPhone in scadenza" "Scade il $END. Reimportala con iloader via cavo, poi scrivi /iphone."; fi
fi
if [ -f "$DIR/cert.pem" ] && ! openssl x509 -in "$DIR/cert.pem" -noout -checkend 2592000 >/dev/null 2>&1; then
  tv-notify warn "Certificato in scadenza" "Il certificato del telecomando scade entro 30 giorni ($(openssl x509 -in "$DIR/cert.pem" -noout -enddate | cut -d= -f2)). Va rifatto con setup.py e poi il telefono va abbinato di nuovo."
fi
latest() { curl -sS -m 20 "https://api.github.com/repos/$1/releases/latest" 2>/dev/null | jq -r 'select(.tag_name) | "\(.tag_name)\t\(.html_url)"'; }
V=$(cat "$DIR/version.txt" 2>/dev/null)
R=$(latest sga95/tv-remote); TAG=$(echo "$R" | cut -f1); URL=$(echo "$R" | cut -f2)
if [ -n "$TAG" ] && [ -n "$V" ] && [ "${TAG#v}" != "${V#v}" ] && [ "$(cat "$S/seen-tv-remote" 2>/dev/null)" != "$TAG" ]; then
  tv-notify info "Nuova versione del telecomando: ${TAG#v}" "Sul Pi c'è la $V. Aggiorna con il Blocco 1 di pi-all-in-one." "📦 Apri la release" "$URL" && { echo "$TAG" > "$S/seen-tv-remote"; CH=1; }
fi
R=$(latest simbasjungles/free-my-tv); TAG=$(echo "$R" | cut -f1); URL=$(echo "$R" | cut -f2)
if [ -n "$TAG" ]; then
  OLD=$(cat "$S/seen-free-my-tv" 2>/dev/null)
  if [ -z "$OLD" ]; then echo "$TAG" > "$S/seen-free-my-tv"; CH=1   # first run: remember, do not announce
  elif [ "$OLD" != "$TAG" ]; then
    tv-notify info "Nuova versione di Free My TV: ${TAG#v}" "Prima: ${OLD#v}. Controlla le note prima di aggiornare il TV." "📦 Apri la release" "$URL" && { echo "$TAG" > "$S/seen-free-my-tv"; CH=1; }
  fi
fi
[ "$CH" = 1 ] && tv-save-state >/dev/null
exit 0
SH

CR=/etc/crontabs/root; LINE='*/2 * * * * /usr/local/bin/tv-remote-watch'
grep -qF "$LINE" "$CR" 2>/dev/null && ok "cron runs the watch every 2 minutes" || { echo "$LINE" >> "$CR"; changed "cron line added to $CR"; }
LINE2='* * * * * /usr/local/bin/tv-bot'
grep -qF "$LINE2" "$CR" 2>/dev/null && ok "cron runs the bot every minute" || { echo "$LINE2" >> "$CR"; changed "bot cron line added to $CR"; }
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
if curl -sS -m 15 "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/getMyCommands" 2>/dev/null | grep -q '"command":"iphone"'; then ok "bot menu has /status and /iphone"
elif curl -sS -m 15 -H 'Content-Type: application/json' -d '{"commands":[{"command":"status","description":"Stato del telecomando e del Pi"},{"command":"iphone","description":"App iPhone reimportata oggi (o /iphone gg/mm)"},{"command":"help","description":"Comandi"}]}' "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/setMyCommands" 2>/dev/null | grep -q '"ok":true'; then changed "bot menu set: /status, /iphone, /help"
else problem "could not set the bot menu (Telegram not reached?): run this block again later"; fi
rc-update show default 2>/dev/null | grep -q '^ *crond ' && ok "crond starts at boot" || { rc-update add crond default >/dev/null; changed "crond added to the default runlevel"; }
rc-service crond status >/dev/null 2>&1 && ok "crond is running" || { rc-service crond start >/dev/null 2>&1 && changed "crond started" || problem "crond did not start: rc-service crond start"; }

if command -v lbu >/dev/null 2>&1; then
  for f in "$ENV" /usr/local/bin/tv-notify /usr/local/bin/tv-remote-watch /usr/local/bin/tv-status /usr/local/bin/tv-bot /usr/local/bin/tv-save-state /usr/local/bin/tv-iphone /usr/local/bin/tv-daily /etc/tv-alerts "$CR"; do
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

After you import the iPhone app with iloader, write `/iphone` (or `/iphone 07/12` for an earlier day): the bot answers with the day it expires and reminds you two days before.

To see an alert for real: `rc-service tv-remote stop`, wait up to two minutes for "TV Remote non risponde", then `rc-service tv-remote start` and wait for "di nuovo online".

## Remove

`sed -i '\#/usr/local/bin/tv-remote-watch#d; \#/usr/local/bin/tv-bot#d; \#/usr/local/bin/tv-daily#d' /etc/crontabs/root`, then `rm /usr/local/bin/tv-notify /usr/local/bin/tv-remote-watch /usr/local/bin/tv-status /usr/local/bin/tv-bot /usr/local/bin/tv-save-state /usr/local/bin/tv-iphone /usr/local/bin/tv-daily` and `rm -r /etc/tv-alerts` and, on diskless, `lbu exclude` the same paths and `lbu commit -d`. The token stays in `/etc/telegram-notify.env` until you delete it.
