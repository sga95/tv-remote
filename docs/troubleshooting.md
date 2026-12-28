<sub>[SGA SecRemote](../README.md) / [Docs](README.md) / When something does not work</sub>

# When something does not work

Find what you see, do what is next to it.

First run `python setup.py --check`. It looks at everything below that it can see and tells you what to do. It changes nothing. Then, if you want, paste all it printed to [the help desk](#ask-for-help): it reads it line by line.

| What you see | Why | What to do |
| --- | --- | --- |
| The page does not open, or spins | The phone is not on the same Wi-Fi (a guest network blocks it), the remote is not running, or the firewall blocks port 8765 | Same Wi-Fi as the computer. Check the step 6 window is open. On Windows with a strict firewall add the rule in [Running on Windows](computers.md#running-on-windows) |
| A white, black or empty page, or "404" | The link is old or mistyped, or this phone is not paired, or you typed the wrong link five times | Use the **owner link** (`https://<computer address>:8765/<the words in admin.txt>`), or pair again with `python setup.py --pair`. After five wrong tries the phone's address is locked out for 5 minutes, whatever it opens; only a phone already paired still gets in with the owner link |
| The browser says "not private" or "not secure" | Normal: the certificate is your own | Tap Advanced, then continue (step 7) |
| The TV loses the Wi-Fi, or does not join it | A weak signal, or the TV's own Wi-Fi | A network cable from the router to the TV. The computer and the phone can stay on Wi-Fi: it is the same network. The first LG was connected this way |
| Buttons do nothing | The TV is in standby or off, debugging is off, or the TV asked for permission and nobody answered | Wake the TV with its own remote. Look at the TV for the "Allow debugging?" box and choose Always allow. Run `python setup.py --check` |
| The first key right after the TV restarted is lost | The connection to the TV is rebuilt by that key | Press it again |
| The TV does not switch on from the phone | Over the network adb talks only to a TV that is awake: a TV in standby usually turns its network off | Switch it on with its own remote, or with HDMI-CEC from another device. The Standby button here puts a TV that is on in standby, after a confirmation; a TV in standby that still answers wakes up with the same button |
| After moving the computer, a new Wi-Fi or a new router: certificate error or the page is gone | The certificate and the paired phone are tied to the computer's address, and the address changed | Run `python setup.py`, answer **Y** to the new certificate, restart the remote, open the owner link on the phone again. To stop it happening: in the router reserve an address for the computer (DHCP reservation), or in Windows Wi-Fi properties set a fixed IP address |
| "Address already in use" or two remotes answer | A second copy is still running | Open Task Manager (Ctrl+Shift+Esc), tab Details, end the `python` or `pythonw` that you do not need. If it was started as administrator, end it from an administrator Task Manager |
| The antivirus quarantines a file or flags a command | Some antivirus programs flag several commands pasted together, or any new program that opens a network port | Never turn the antivirus off and never add an exception for it. Run each command alone, as written here, check the SHA-256 of the download (step 3), and if a file is still blocked stop and report it (SECURITY.md) |
| You lost the links | They are in two small files | Open `token.txt` (plain link) and `admin.txt` (owner link) with Notepad: each holds the words of its link. The link is `https://<computer address>:8765/<the words>` |
| The remote works but the TV reacts late | Wi-Fi is weak | Move the router closer, or use a cable for the TV |
| Slow or lost key presses with the computer on a powerline adapter | The powerline link is weak or shares the circuit with a noisy device | Plug the adapter into a wall socket, away from heaters and chargers; measure with `ping` (see [The computer is on a cable](computers.md#the-computer-is-on-a-cable-in-another-room-through-a-powerline-adapter)) |

## Ask for help

[The help desk on Telegram](https://t.me/sga_secremote_help_bot), in English and Italian. Which TV, then one step at a time; or paste what the program wrote. A program answers, not an AI. If you are completely stuck, a person gets your message and answers in the same chat.

- **It is optional, and far from the remote.** The remote never talks to it, knows nothing of it and works without it. No other part of this project needs Telegram.
- **What it sees:** what you write there, through Telegram and Cloudflare. It hides the home addresses, secret links and serial numbers it recognises, and you read the text again before it goes: something can slip through. It keeps no messages.
- **Never send** the two secret links, the QR code, `token.txt`, `admin.txt`, `device.txt` or `key.pem`.
- Without Telegram: [an issue](https://github.com/sga95/tv-remote/issues/new), with the same care.

## When addresses change

Most home routers hand out addresses by themselves (DHCP), and an address can change after a restart of the router or a long time off.

- **The TV gets a new address: one tap on the owner page.** When the setup remembered the TV (`tv_id.txt`), the remote notices that the TV stopped answering, waits 90 seconds, then looks on the home network once for the TV with that identity, and again every 10 minutes while it is missing. It asks the same question as `precheck.py --tvs` (a Cast query and one short connection to port 5555 on each home-network address); it never starts adb with another device, so no other device shows an "Allow debugging?" box. What it finds is only offered: the owner page says "A device that claims to be your TV answers at <address>. Use it only if your TV is on now." with a **Use the new address** button, and the owner panel lists it ("the TV may have a new address: the owner page asks"). The TV announces its identity openly, so another device could copy it while the TV is off: tap the button only while your TV is on. When two addresses claim the identity, nothing is offered. The button writes the new address in `tv.txt` and the owner panel lists "the owner moved the remote to the TV's new address". A TV that is not a Google Cast device has no identity to remember: give it a fixed address in the router.
- **The computer gets a new address: pair the phone again.** The certificate and the phone's pairing are made for the computer's address, on purpose: a phone never trusts another address. Run `python setup.py`, answer **Y** to the new certificate, start the remote again, then `python setup.py --pair`. An installed phone app must be paired again too (Open in the app).
- **To avoid both:** in the router's page look for "DHCP reservation", "static lease" or "address reservation" and reserve an address for the computer (and for the TV). Each router names it differently; it is usually under LAN or DHCP settings.
