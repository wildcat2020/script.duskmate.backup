# Draft: Kodi repo-scripts submission

Title: `[script.duskmate.backup] 0.1.13`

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
- Version: `0.1.13`
- Maintainer: Duskmate owner (owner supplies account/contact on submission)
- Source: `https://github.com/wildcat2020/script.duskmate.backup`
- Licence: MIT; upstream copyright retained
- Upstream: `robweber/xbmcbackup` by Rob Weber (MIT)
- Kodi branches: Omega and Piers
- Test result: 12 unit tests passed; kodi-addon-checker reported zero problems
  on Omega and Piers (attach Phase 7.4 evidence)

This file is a draft only. No PR has been opened.
