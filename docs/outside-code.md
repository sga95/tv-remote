<sub>[SGA SecRemote](../README.md) / [Docs](README.md) / Code from outside</sub>

# Dogana: the standard for code from outside

Six rules for every name a project takes from outside: a package, an action, a download, a system program. Version 1, 2026-12-27.

*Dogana* is the Italian word for customs, the office at a border. Nothing crosses undeclared, and each rule is something a customs office does.

A name from outside is a promise that the code behind it stays the same. A package name can be registered by someone else, a tag can be moved to another commit, a file on a server can be replaced. The rules leave as few of these promises as possible, and say which ones are left.

## The rules

| | Rule | In practice | At customs |
| --- | --- | --- | --- |
| 1 | **Do without.** | The first choice is the language's standard library and the code in the repository. No name, nothing to take over. | nothing to declare |
| 2 | **Freeze what stays.** | A name that stays is fixed by its content, not by a label that can move: an action by its full commit, a package by the hash in a lockfile, a download by a SHA-256 written in the repository. | sealed goods: the hash is the seal |
| 3 | **Name what cannot be frozen.** | A system package manager, a runner image, a maker's installer. Each one has a line in the table of its repository, with who answers for it. Nothing from outside is used without a line. | declared goods, with the name of who answers for them |
| 4 | **A test, not a promise.** | Every line of the table is kept true by a test that fails. A line checked by hand says so. | the officer who compares the declaration with the goods |
| 5 | **A new name is the owner's decision.** | It arrives by pull request: one new line in the table, with the reason and what was measured. The test fails until the line is there. | only the owner signs a new import |
| 6 | **The price is written.** | What a rule costs is measured and written down. An estimate is called an estimate. | the duty, paid and on paper |

Where it comes from: this repository already followed rules 1 and 4 (no package, and a test that says so). The owner's website already followed rule 2 (every action fixed by its full commit, every package by the hash in its lockfile). Each had one half. The standard is the two halves together, plus the list of what neither half covers.

## This repository

Everything SGA SecRemote takes from outside, on 2026-12-27. `python test_remote_fast.py` compares the tables with the workflows, the build scripts and the guides: a name that is used and not listed, or listed and no longer used, fails the test.

**Nothing to freeze, because nothing is there (rule 1)**

| What | How many | Kept true by |
| --- | --- | --- |
| Python packages outside the standard library | 0 | the imports check, on every script |
| GitHub Actions from outside | 0 | the workflows check. Three of the eight workflows call others of this repository, and that is all. |
| Lines that install a package by name, or pipe a download into a shell, in the workflows and the scripts | 0 | the workflows check |

**Frozen by its content (rule 2)**

| Name | What it is | Used by | Frozen by |
| --- | --- | --- | --- |
| `github.com` | this repository, and nothing else from there | every workflow | the commit of the run |
| `storage.googleapis.com` | R8 9.5.36, Google's tool that turns Java classes into Android code | the Android app's build script, on a computer without an Android SDK | its SHA-256, written in the script |
| `repo1.maven.org` | android-all 14, the Android classes the app is compiled against | the same | its SHA-256, written in the script |

**Not frozen, and named (rule 3)**

| Name | What it is | Who answers for it | Why it is not frozen |
| --- | --- | --- | --- |
| `ubuntu-latest`, `windows-latest`, `macos-26` | the computers GitHub lends to the workflows, with Python, git, Java, Chrome, the Android SDK tools and Xcode on them | GitHub | the label is GitHub's, and it moves when GitHub renews the image |
| `platform-tools`, `emulator`, `system-images;android-31;android-tv;x86`, `system-images;android-33;android-tv;x86`, `system-images;android-34;android-tv;x86`, `system-images;android-34;google-tv;x86`, `system-images;android-36;android-tv;x86`, `system-images;android-36;google-tv;x86` | the six [virtual TVs](virtual-tvs.md) and what starts them | Google | Google's installer takes the current revision of each and checks it against Google's own list |
| `system-images;android-29;default;x86_64`, `system-images;android-34;default;x86_64`, `system-images;android-36;default;x86_64` | the three phones the Android app is tried on | Google | the same |
| `Python.Python.3.13`, `Google.PlatformTools` | the two programs `install.cmd` installs on Windows; `lg-start.cmd` installs the first one, if it is missing, after asking | winget, the installer that comes with Windows | winget takes the current version and checks the maker's file against the hash in its own list |
| `python3`, `adb`, `android-tools`, `openssl`, `openssh-keygen`, `curl`, `jq` | what the guides ask you to install on Linux and on the Pi (`openssh-keygen` only to check the signature of a release) | your distribution (Debian, Alpine, Fedora and the others) | the distribution signs its own packages |
| `aapt`, `zipalign`, `apksigner`, `zip` | the tools that build the Android app on a computer without an Android SDK | the distribution | the same |

Not in the tables: what your TV and your phone already run (Android, webOS, the browser), and this project's own download, which the [install page](install.md) and the [Pi runbooks](agents/README.md) check by its SHA-256.

## What it costs

| Rule | What it costs here | How it is known |
| --- | --- | --- |
| 1, no action from outside | Each virtual TV downloads its Android image again on every run: 36 to 66 s, in a run of 5 min 20 s to 5 min 49 s. Keeping the images between runs needs GitHub's cache action. It would give back an estimated 20 to 30 s: an estimate, not measured. | the times of the runs of 2026-12-26 |

## What already exists, and what this adds

Looked for on 2026-12-27. Each rule taken alone is known practice, and larger standards cover more ground:

| Standard | By | What it covers | Size |
| --- | --- | --- | --- |
| [S2C2F](https://github.com/ossf/s2c2f), Secure Supply Chain Consumption Framework | OpenSSF, first written at Microsoft | how an organization takes open source in: ingest, scan, inventory, update, audit, enforce, rebuild, fix | 8 practices, 4 levels of maturity |
| [Scorecard, the Pinned-Dependencies check](https://github.com/ossf/scorecard/blob/main/docs/checks.md#pinned-dependencies) | OpenSSF | finds what is not fixed by a hash in Dockerfiles, shell scripts and GitHub workflows | one check of a score |
| [SCVS](https://scvs.owasp.org/), Software Component Verification Standard | OWASP | inventory, bill of materials, build environment, package management, component analysis, provenance | 6 families of controls, 3 levels |
| [Secure use of GitHub Actions](https://docs.github.com/en/actions/reference/security/secure-use) | GitHub | among other things, an action fixed by its full commit | a guide |

Rule 2 is the Pinned-Dependencies check and GitHub's own advice. The table of rule 3 is a small inventory, as in S2C2F and SCVS. Not found in them, and the reason for a name of its own:

- **Do without comes first.** They start from the moment a dependency comes in. Here the first rule is to have none, and it is tested.
- **What cannot be frozen has a register.** They ask for an inventory of components. Here the runner image, the system packages and the maker's installers are on the page too, each with who answers for it.
- **The test reads both ways.** A name used and not listed fails, and so does a name listed and no longer used: the page cannot say more than the repository, or less.
- **The price is written.** What a rule costs, measured.
- **One page.** Six rules a project of one person can follow in an afternoon.

What Dogana does not cover, and they do: what to do when a frozen name turns out to be flawed (scan, update), who built an artifact and how (provenance, rebuilding). It is a border check, not a replacement for them.

## Use it in another repository

1. Link this page and say which version you follow.
2. Write the three tables for that repository: what is not there, what is frozen, what is named.
3. Write the test that compares the tables with the files, and run it on every change that can add a name.
