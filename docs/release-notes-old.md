<!-- The notes of a release that is no longer the latest. make_notes.py --old fills the fields in double braces and
     drops this comment; the workflow "Older release notes" publishes the result. The latest release uses release-notes.md. -->
<p align="center"><b>Your phone becomes the remote of your Android TV or Google TV.</b><br>
Everything stays in your home: no account, no cloud, no app store. Free.</p>

{{older}}

<p align="center"><img src="{{hero}}" width="640" alt="{{hero_alt}}"></p>

<p align="center"><a href="{{zip_url}}"><b>⬇️ Download tv-remote-{{version}}.zip</b></a></p>

## ✨ New in {{version}}

{{news}}

{{recent}}

Every change, with how it was checked: [CHANGELOG.md]({{blob}}CHANGELOG.md).

## 🚀 Install this version

The steps for this version are in its own guide: **[README.md at {{tag}}]({{blob}}README.md)**.{{precheck}}

## 🔒 Check the files (optional)

On the computer open **PowerShell** and type `Get-FileHash $HOME\Downloads\tv-remote-{{version}}.zip` (or the name of the other file). The long number must be the same as here (capital or small letters do not matter).

{{files}}

<sub>tv-remote-{{version}}.zip · SHA-256: {{zip_sha}} · {{zip_size}} bytes</sub>
