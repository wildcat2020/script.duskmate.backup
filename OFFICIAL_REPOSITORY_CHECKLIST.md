# Kodi official repository checklist

Target branches: Omega and Piers. Prepared 3 December 2026; not submitted.

- [x] Python 3 entry points and `xbmc.python` 3.0.1.
- [x] Complete, unobfuscated source included.
- [x] `LICENSE.txt` retains the upstream MIT copyright and terms.
- [x] Upstream is `robweber/xbmcbackup`, MIT licensed by Rob Weber; provenance,
      modifications and accepted scan exceptions are recorded in `UPSTREAM.md`.
- [x] `addon.xml` includes en_GB metadata and a source URL.
- [x] 256x256 opaque icon and 1280x720 fanart.
- [x] No bundled media helper, scraper, player pack or streaming-provider add-on.
- [x] No code that adds a third-party Kodi repository.
- [x] No permanent cloud credential; transfers use short-lived URLs.
- [x] Legacy Dropbox support removed; no PyDrive/Google Drive implementation is
      present. Only local storage and Duskmate encrypted transfers remain.
- [x] Development files and tests excluded from the submission folder.
- [x] Kodi addon-checker reports zero problems for Omega and Piers.
- [ ] Owner makes the source repository public before submission; the checker
      currently cannot validate the private source URL.
- [ ] Owner reviews the official repository's no-monetisation rule with Team Kodi.
- [ ] Owner forks `xbmc/repo-scripts`, adds the packaged add-on as one commit and
      submits the pull request.

Official references:

- https://kodi.wiki/view/Add-on_rules
- https://kodi.wiki/view/Submitting_Add-ons
- https://github.com/xbmc/repo-scripts
