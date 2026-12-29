<sub>[SGA SecRemote](../README.md) / [Docs](README.md) / Read the code</sub>

# Read the code

Which file does what, and which files appear only on your computer.

`remote_fast.py` is written to be read top to bottom, with a map at the top and a comment on every decision: settings, the complete list of commands, secrets and pairing, talking to the TV, the owner panel, the page (style, behaviour, buttons), the web server, start.

| File | Purpose |
| --- | --- |
| `remote_fast.py` | The whole server and page. Standard library only. |
| `test_remote_fast.py` | Assert checks, run on a temporary copy with its own secrets. |
| `precheck.py` | The check before the download: this computer, the home network and the TVs on it. Only looks, changes and downloads nothing; says READY or what is missing. Also published on its own in each release. |
| `setup.py` | Guided setup: checks the files, finds adb, asks for the TV, creates the certificate and secrets, runs the checks. |
| `make_package.py` | Builds the one-file download with its SHA-256 (for maintainers). |
| `home_data.py`, `home_data_ok.txt`, `test_home_data.py`, `.github/workflows/home-data.yml` | Stops a pull request, a push or a release that could say something about a home: any hour, the name of a computer, a picture that nobody has opened. The list holds what is accepted, made up or a setting (for maintainers; not in the download). |
| `sign_release.py`, `test_signature.py` | Signs a published release on the maintainer's computer, and the test of the check that the Pi does (for maintainers; not in the download). |
| `make_notes.py`, `docs/release-notes.md`, `docs/release-notes-old.md`, `.github/workflows/old-notes.yml` | The text of each release: the templates (the latest release, and the older ones) and the script that fills them with the version's lines from `CHANGELOG.md` and the size and SHA-256 of its files (for maintainers; the release workflows run it; not in the download). |
| `make_docs.py`, `docs/design/*.svg` | Draws the README's numbers and the [architecture](architecture.md) pictures from the code (for maintainers; the script is not in the download). |
| `cve_data.json` | Known Android security fixes (Critical and High) from the official bulletins, with source and date. Read by the Known flaws panel. |
| `CONTRIBUTING.md`, `docs/agents/test-your-tv.md` | Who wants to help: which TVs are missing, and how to try one without breaking anything, also with an AI. |
| `virtual_tv.py`, `tvs/*.json`, `docs/virtual-tvs.md`, `.github/workflows/virtual-tvs.yml` | Virtual TVs: every switch pressed on Google's Android TV emulators, the answers saved, and how to do it with another TV (only the guide is in the download). |
| `make_cve_data.py` | Rebuilds `cve_data.json` from the official bulletins (for maintainers; the only Python script that goes online; not in the download). |
| `LICENSE` | GNU Affero General Public License v3. |
| `SECURITY.md` | How to report a security problem. |
| `docs/layouts.jpg`, `docs/parts/*.png`, `docs/setups/*.svg`, `docs/gestures/*.svg` | The pictures of the README and of `docs/`. They are in the download too, with `docs/agents/`, `docs/proofs/` and `docs/smart-layout.md`, so the links of the README inside the zip work offline. |
| `.github/workflows/release.yml` | Publishes a release from one manual run, only after the virtual TVs pass (for maintainers; not in the download). |
| `.github/workflows/already-green.yml` | Looks for a green run on the very same files, so that main and a release do not try twice what a pull request has just tried. |
| `test_combos.py` | Every key of the page pressed after every other key, in a real browser, against a stand-in TV: [Key combinations](combinations.md). |
| `.github/workflows/checks.yml` | Runs the test scripts, the saved TVs and the key combinations on every push to a pull request, whatever it changes, and on main and before a release when those files have not been tried yet: the tests also read the guides, the workflows and the build scripts ([Dogana](outside-code.md)). |
| `android/` | The optional Android app: one activity, a link checker, `build.sh`. No Gradle, no library. Not in the download. |
| `ios/` | The optional iPhone app: four Swift files (the app, the opening animation, the link checker and its self-check), `build.sh`, two small Python helpers for the icon and `Info.plist`. No Xcode project, no library. Not in the download. |
| `.github/workflows/android.yml`, `ios.yml` | Build the apps on a pull request (nothing published) or by hand (file attached to a draft release). No third-party action. |
| `SHA256SUMS` | Only in the download: the hash of every file inside, checked by `setup.py`. |
| `version.txt` | Only in the download: the release number, shown at the bottom of the page with its kind (`stable` for the latest release, `beta` for a pre-release). |

Files that exist only on your computer, next to the script:

| File | Purpose |
| --- | --- |
| `tv.txt` | TV address and adb port, for example `192.168.1.50:5555`. Required. |
| `adb.txt` | Path to `adb` (optional, defaults to `adb` on PATH). |
| `cert.pem`, `key.pem` | TLS certificate and key. Required: no certificate, no start. |
| `token.txt` | Secret for the plain remote URL. `setup.py` writes nine random words (64 bits; five before this version, kept until you delete the file and run `setup.py` again, then pair again); if the server has to create it itself (no setup) it uses a random URL-safe string instead. |
| `admin.txt` | Second secret for the owner URL, same rule as `token.txt`. |
| `device.txt` | SHA-256 hashes of paired cookies, one per line, each with the time it was paired (a line without a time, written by an older version, gets the time of the first start after the update). A pairing older than 90 days is refused and left out. Created on pairing. |
| `tv_id.txt` | Only when the setup remembered the TV: the SHA-256 of the TV's Google Cast identity, used to find the TV again after its address changed. |
| `pair.txt` | Only while a QR code is waiting: the SHA-256 of its one-time code and the time it ends. Written by `python setup.py --pair`, readable by your user only, emptied by the remote when the code is used, or at the first try after it expired (an expired code opens nothing). |
| `trusted.txt` | Only after you trusted an app on the owner page: the package names, one per line, at most 100. |
| `keys.txt` | Only after you pressed Key expiry: `never` or `week`, set again each time the remote starts. |
| `choices.txt` | Only after you pressed Unused services or Bluetooth: the last choice of each, set again when the TV undid it. |
| `trial.txt` | Only if you create it, with `on` in it: the parts not yet tried on a real TV (the flick gesture, the song finder) can then be used. Without it they are on the page, off, as work in progress. |
| `songfinder.txt` | Only after you pressed Song finder on the owner page: `on` or `off`. Without it the song finder is off. |
| `tv-changes.log` | Only when the TV undid a kept choice: date, time and what changed; for Bluetooth also the TV's start reason and the app it says turned the radio on, never the radio's address or name. |
| `stop.txt` | Only during a [security stop](security.md#the-security-stop): while it is there the remote shows the service page and sends nothing to the TV. Written and deleted by `/stop` and `/reopen`, or by you. |
| `alerts.txt` | Only if you create it (the Telegram alerts on a Raspberry Pi do); the remote never creates it. Each security record is then added with when and what, never who: any address in the text is masked. Emptied when it grows past 64 KB. |

The secret files and the key are never committed or published. `token.txt`, `admin.txt`, `device.txt`, `pair.txt` and `key.pem` are written readable by your user only; an older secret file or `key.pem` readable by everyone is closed when the remote starts. On Windows that cannot be set this way, and the rights of your user folder apply. The code holds no personal data.
