<sub>[SGA SecRemote](../README.md) / [Docs](README.md) / Publishing a release</sub>

# Publishing a release

For the maintainer: five steps, all on GitHub, also from a phone.

For the maintainer. A release takes five steps and no computer at home: everything happens on GitHub, also from a phone. The install guide always links to the latest release, so no text needs a new number.

There are two kinds of release, and the page shows which one is running, at the bottom:

- **stable**: a full release, the latest one: the one the guide and the Raspberry Pi runbooks install. Its CHANGELOG entry says what was tried on a phone and a TV, and what not yet.
- **beta**: ideas that are in the code but that the maintainer has not tested yet. It is a pre-release, never the latest: nobody gets it without choosing it.

**Step 1. Refresh the list of known fixes (only if a new Android bulletin is out).** Run `python make_cve_data.py` and merge the changed `cve_data.json`. **You should see:** a newer date in the Known flaws panel after the release. **If not:** the script stops without writing when the bulletin site cannot be read; release with the old list and try again next time.

**Step 2. Name the release in the changelog.** Add a `## <version> (<date>)` heading at the top of `CHANGELOG.md`, for example `## 1.2.0 (2026-11-14)`, with one line on what it holds, and merge it. That line, and anything else above the first bullet, becomes the "New in" of the release page; a picture there (`![text](file.jpg)`) goes at the top of the page. **If not:** without that heading step 3 stops with "CHANGELOG.md has no heading".

**A security stop is open?** While `SECURITY-STOP.md` is in the repository the release stops at the tests, on purpose. Merge the change that closes the flaw and takes that file away, then go on. [In detail](security.md#the-security-stop).

**Step 3. Run the release.** On github.com/sga95/tv-remote open **Actions**, **Release**, **Run workflow**, type the version (three numbers, for example `1.2.0`) and confirm. First the remote must have passed the tests and the virtual TVs ([docs/virtual-tvs.md](virtual-tvs.md)) on these very files: right after the merge of a green pull request they have, and it takes seconds; otherwise they run now, about six minutes. A switch that worked before and no longer does stops everything here. Then it builds the zip with `make_package.py`, runs the tests inside it, creates the tag `v<version>` and publishes the release as the latest one: this is the **stable** release, the one every new install and every Pi `/update` takes, so run it with three numbers only for a version you are ready to give to everyone. A version that ends in `-beta` (for example `1.4.0-beta`, then `1.4.0-beta.2`) is published as a **pre-release** instead: it is never the latest, so the guide and the Raspberry Pi runbooks keep the last full release, and whoever wants to try it takes the zip and its SHA-256 from that release page by hand. **You should see:** a green check after about a minute. **If not:** open the run and read the last red line: a virtual TV marked `WORSE THAN THE SAVED RECORDING` (it names the switch), a failed test, a version that is not three numbers (with or without `-beta`), or a version already published. Nothing is published when a step fails.

**Step 4. Check the result.** Open github.com/sga95/tv-remote/releases/latest. **You should see:** `tv-remote-<version>.zip` and the release text from `docs/release-notes.md`: what is new, the install steps, and the size and SHA-256 of each file. To check it yourself, run `python make_package.py <version>` on the same commit: the build is reproducible, so the hash is identical. The release before it still shows the full install steps of its time: to give it the look of an older release (a link to the latest, its own guide and files), open **Actions**, **Older release notes**, **Run workflow** and confirm `all` (or type its tag, for example `v1.2.0`). **You should see:** each older release with a yellow "An older version" box at the top and the title "SGA SecRemote <version>"; its old text is in the run's log. It never makes an older release the latest, and it refuses the latest release's own tag.

**Step 5. Update the running copies.** A release changes nothing on the computers that run the remote. On each one, download the new zip, check it as in step 3 of [Get it running, step by step](install.md#get-it-running-step-by-step), copy the files over the old ones (the secrets, the certificate and `tv.txt` stay) and restart the remote.

Notes: the "Run workflow" button exists only while Actions is enabled for the repository (Settings, Actions, "Allow sga95 actions and reusable workflows"); the workflow uses no third-party action and starts only by hand; the token that may publish is given only to its last step, after the tests and the build. A published version number is never reused: fix and publish the next one.
