# Security policy

## Reporting a vulnerability

Please report it privately: on the repository page open **Security > Report a vulnerability** (GitHub private vulnerability reporting). Do not open a public issue for a security problem.

Include: what you found, the steps to reproduce it, the version (the SHA-256 of `remote_fast.py` or the release name) and what you expected. Never include real secrets or home-network addresses.

This is a small project kept by one person: reports are read on a best-effort basis, with no guaranteed response time and no bounty. A confirmed problem is fixed in a new release and credited if you wish.

A 0-day or a critical flaw stops everything else until it is closed: the running remote ([the security stop](docs/security.md#the-security-stop)) and this repository, where nothing is merged or released while `SECURITY-STOP.md` is there.

## What is in scope

The code in this repository: the server (`remote_fast.py`), the check before the download (`precheck.py`, also published on its own), the guided setup (`setup.py`), the Windows installer (`install.cmd`, which installs three programs with winget and registers a task at sign-in), the package builder (`make_package.py`), the release workflows (`.github/workflows/`), the optional phone apps (`android/`, `ios/`) and the Raspberry Pi runbooks in `docs/agents/`, whose scripts run as root, the Telegram bot included. The bot's `/update` installs only the latest published release, from that release's tag, and stops on any hash that does not match; it first shows the owner the tag and the SHA-256 of each page it would run and runs those same bytes only after the owner sends back a code, and it refuses a release older than the remote installed. Known limit: until the owner puts the maintainer's public key on the Pi by hand (`/etc/tv-alerts/release-keys`, see `docs/agents/pi-telegram-alerts.md`), it trusts GitHub's TLS and the published release alone, so a harmful release that is newer than the installed one would still run once the owner confirms it. With the key there, it runs only a release signed on the maintainer's own computer (`sign_release.py`). In particular anything that lets a device without the secret or the paired cookie control the TV, anything that makes the remote contact a host other than the TV (the Telegram bot reaches only Telegram and GitHub, by design), and anything that leaks a secret.

## What is not in scope

Android Debug Bridge (a Google program), Windows, the TV and the phone's browser, and any problem that needs an attacker who already controls the computer or an unlocked paired phone. The known limits are listed in [docs/security.md](docs/security.md#known-limits).

## Supported versions

Only the latest release.
