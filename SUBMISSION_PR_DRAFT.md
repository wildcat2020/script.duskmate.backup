# Draft: Kodi repo-scripts submission

Title: `[script.duskmate.backup] 0.1.15`

## Description

New Python 3 settings-backup and recovery utility, based on the MIT-licensed
`script.xbmcbackup`. Duskmate Backup can create local backups and accept a
short-lived encrypted transfer request from the Duskmate Android app. Legacy
Dropbox support was removed and no Google Drive/PyDrive path is present. It does not
provide or resolve media, add repositories, install third-party add-ons, or include
scrapers or player packs.

The source is split into a minimal Kodi entry point plus argument, interactive
and Duskmate-action modules for review. Encrypted transfers use caller-supplied,
short-lived signed URLs; the add-on stores no cloud-provider credential.

## Checklist response

- Add-on ID: `script.duskmate.backup`
- Version: `0.1.15`
- Maintainer: Duskmate owner (owner supplies account/contact on submission)
- Source: `https://github.com/wildcat2020/script.duskmate.backup`
- Licence: MIT; upstream copyright retained
- Upstream: `robweber/xbmcbackup` by Rob Weber (MIT)
- Kodi branch: Omega (Kodi 22 also installs Omega add-ons; use a Piers
  submission only if branch-specific code is required)
- Test result: attach the current unit-test, kodi-addon-checker and
  kodi-review-bot results for 0.1.15

This file is a draft only. No PR has been opened.
