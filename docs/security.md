<sub>[SGA SecRemote](../README.md) / [Docs](README.md) / Security model</sub>

# Security model

Who gets in, what they can do, and what stays open.

```mermaid
flowchart TD
    R["A request arrives"] --> A{"From a home-network address?"}
    A -- no --> X["404, recorded"]
    A -- yes --> L{"Address locked out?<br>(5 wrong secrets, 5 minutes)"}
    L -- "yes, unless the owner secret on a paired phone" --> X
    L -- no --> S{"Right secret in the address?"}
    S -- "owner secret" --> OK["Allowed"]
    S -- "remote secret" --> K{"Cookie of a paired phone?"}
    K -- yes --> OK
    K -- no --> X
    S -- "pairing ticket of this address:<br>GET of the bare address, unused, under 10 minutes" --> P["Pairing cookie for the app, nothing else"]
    S -- "QR code of setup.py --pair:<br>GET of the bare address, once, under 10 minutes" --> Q["Owner page, which pairs the phone"]
    S -- wrong --> X
    OK --> T{"Name found in a fixed table?"}
    T -- yes --> TV["One fixed command to the TV"]
    T -- no --> X
```

- **Closed by default.** It needs `tv.txt`, a certificate and a paired device before the plain URL answers. Without a certificate it refuses to start and never falls back to plain HTTP (TLS 1.2 minimum).
- **Home network only.** Binds to the laptop LAN address only, serves private-range clients only.
- **Two secrets** in the URL path, compared in constant time. Five wrong secrets in a row, each within five minutes of the one before, lock that client address for five minutes; a wrong secret older than five minutes is forgotten, so an occasional slip never adds up to a lockout. Each request takes its place in the count before its secret is looked at, so of many wrong secrets sent at the same moment only five are tried. A wrong secret that another web page made the phone's browser send (the browser marks it: `Sec-Fetch-Site` cross-site or same-site, or an `Origin` that is not the remote's own address) is refused too, but counted apart: it can lock out only requests marked the same way, never the remote page itself, so a site the phone visits cannot lock you out. A program can forge the marks; it then gets five more tries, not unlimited ones. A locked address is refused whatever it sends, the owner secret, the QR code and the app ticket included; only the owner secret from a phone already paired still gets through, so the owner is never locked out at home. The pairing ticket of the app link is not a third secret: it pairs one app once and gives access to nothing by itself. Nor is the QR code of `setup.py --pair`: a one-time code (only its SHA-256 is kept, in `pair.txt`) that opens the owner page once, within 10 minutes, from any home-network address.
- **Pairing.** The owner URL (typed, or opened by the QR code), or a one-time ticket from the owner page for the app, gives the device a random 256-bit cookie (`Secure`, `HttpOnly`, `SameSite=Strict`, 90 days). The server stores only its SHA-256 hash (newest ten devices) with the time of the pairing, compares in constant time, and refuses a pairing older than 90 days itself, so a copied cookie does not work for ever. A lost device: change the secrets too (see [Unpair a device](computers.md#unpair-a-device)). Encrypting the cookie would add nothing: it is opaque random data and already encrypted by TLS.
- **Fixed commands.** Commands to the TV come only from fixed tables (keys, apps, sound presets, 1 to 5 volume steps, blocks of 5 arrow presses, 1 to 40 erases for the keyboard, the four privacy switches, revoke all, the Cast, ad, unused services, key expiry and Bluetooth switches, optimize, clean restart). User input is only a lookup key, never part of a command. The one exception is the keyboard's text: it must match `[A-Za-z0-9 ]`, 1 to 40 characters, as a whole, so nothing the TV's shell would read as an instruction (quotes, `;`, `$`, `&`, `|`, newlines) can get in, and it is never recorded. POST only; no CSRF risk because the secret is in the URL and not in a cookie.
- **Strict response headers** (no-store, CSP with `default-src 'none'`, nosniff, no referrer, no framing, no camera/microphone/location). Requests and secrets are never logged. Nothing is recorded about what is watched.
- **Traffic watch.** Every 15 seconds the server checks its own and adb's connections. Anything to the internet or to a host other than the TV is recorded and turns the panel to ALERT until the remote is started again. Inbound from non-LAN addresses is recorded too. Limits: Windows only (it reads `tasklist` and `netstat`), TCP only, sampled every 15 seconds, so a very short connection can be missed. On other systems the panel says "not available on this system" and does not start the watch.
- **Exclusive port bind.** A second server cannot share the port, except, on Windows, a program of the same user that asks to share it (`SO_EXCLUSIVEADDRUSE` is not set; not tested).
- **One slow connection holds up only itself.** The encrypted handshake runs in each connection's own thread, so a device that connects and sends nothing cannot stop the remote from answering the others.

## The security stop

With a 0-day or a critical flaw open in something the remote uses, the remote stops until it is closed. Being off is safer than being useful.

| | How |
| --- | --- |
| Turn it on | Raspberry Pi with the [Telegram alerts](agents/pi-telegram-alerts.md): `/stop`, then the code. Any computer: create a file named `stop.txt` in the remote's folder. |
| While it is on | Every page is a short service page. Every other request of a paired phone is answered 503, "stopped". Nothing is sent to the TV, by a tap or by the remote itself, and the links that were open are closed (Android TV within 5 seconds, LG at the first request). No phone can be paired. Who may not come in gets the same 404 as always. |
| Turn it off | Only by hand, once the fix is installed: `/reopen` and the code, or delete `stop.txt`. No restart. |
| On this repository | While `SECURITY-STOP.md` is here (one line on what is open), the self-check fails, so no pull request is green and no release is built. The change that closes the flaw takes the file away. |

Limits: nothing turns it on by itself, a person does. It is made by the same program, so a flaw that lets someone run code on the computer goes past it: then switch the service off (`rc-service tv-remote stop`) or unplug the computer. `/update remote` asks the TV whether it answers also during a stop, because the installer needs it. The known flaws of the TV's own system do not count: only its maker can close them ([When updates stop](#when-updates-stop)).

## Known limits

- The volume bar shows the level read when the Future layout opens, when the page comes back to the front and after each drag, so a change made meanwhile with another remote shows only then.
- A long drag takes the TV a few seconds to follow (about 8 steps per second, the TV's own limit for key presses over adb).
- The volume safety limits apply to the Future bar only, not to the Vol+ key of the other layouts.
- The 90s D-pad sends one step per press (no hold to repeat).
- No cap on simultaneous LAN connections.
- Self-signed certificate (the browser warns, trust on first use). `python setup.py --pair` prints the certificate's SHA-256 fingerprint: compare it with the one in the browser's certificate details before you accept the warning.
- The owner page holds the **Open in the app** link with a one-time pairing ticket, the secret of the plain remote and the certificate hash, never the owner secret. On iPhone, an app on the same phone that takes the link before yours (on Android the link names this app, so no other app can take it) gets a pairing of the plain remote, not the owner page, and your own pairing is then refused: load the owner page again for a new link. The owner panel counts the pairings by ticket since the remote started (`app pairings by ticket`, and `last app pairing` with time and address) and lists each one among its 8 newest records (`app paired with a ticket`); later records push it out of that list, the count stays, and a restart sets it back to 0. If the count is higher than the pairings you made, delete `device.txt`, restart and pair your devices again (see [Unpair a device](computers.md#unpair-a-device)). Tickets are kept in memory only and are gone when the remote restarts.
- A paired phone that is unlocked can use the remote, all of it: on the plain remote too, every switch of the Privacy and Security panels and Clean restart work, not only the keys. This is a choice, kept on purpose: the phones you pair are your household's. Only the owner page shows the status panel, trusts apps and moves the remote to the TV's new address.
- The link from the computer to the TV (adb over the network, port 5555) is not encrypted: a device on the same network can read the keys and commands sent to the TV. The link from the phone to the computer is encrypted. Keep the TV and the computer on your own network, away from guests (see [When updates stop](#when-updates-stop)).
- The first key after the TV was off can be lost.
- The certificate is tied to the laptop's LAN address and has a one-year life.

## When updates stop

A TV that no longer receives system updates keeps every flaw found after its last patch. No remote can patch it. What helps is to give those flaws less to work with:

| Step | Where | Why |
| --- | --- | --- |
| Check for a system update first | TV menu | The only real fix. |
| Block the microphone and the camera, revoke their permissions | Privacy panel | A flawed app cannot listen or watch. |
| Update the apps and the system WebView from the store while the store still serves them | TV app store | Many attacks arrive through web content inside apps. |
| Remove apps you do not use, turn off unused services | TV menu, Security panel | Less code that can be attacked. |
| Put the TV on a network of its own | Your router | Other devices cannot reach the TV, nor the TV them. The computer with the remote must stay on the TV's network, and the phone must be able to reach that computer: a plain guest Wi-Fi usually blocks both. The remote cannot do this for you. |
| Let only the computer with the remote reach the TV's port 5555 | A router that separates networks, or a firewall between the TV and the rest | It closes the way of CVE-2026-0073 to every other device at home. The remote cannot do this for you, and it was not tried here. |
| If you only use local sources, block the TV's internet access | Your router | Most attacks need the TV to reach the internet. Streaming apps stop working. |
| On a TV with a network cable, turn Wi-Fi off | TV menu | It closes the ways in over the radio of the Wi-Fi. |
| Turn off casting (Security panel) and network debugging (TV menu) when you do not need them | Security panel, TV menu | Fewer open doors on the home network. This remote needs network debugging to work. |

What stays exposed whatever you do: flaws in the system itself that an app you still run, or a device on the same network, can reach. An isolated network and fewer apps shrink that risk; they do not remove it.
