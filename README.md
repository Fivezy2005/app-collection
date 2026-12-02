# App Collection

My personal AltStore / SideStore / Feather source. Public repo, auto-synced every 6 hours.

Add this source URL in your signing app:

```
https://raw.githubusercontent.com/Fivezy2005/app-collection/main/apps.json
```

## Apps

- Pure Live (`wzgrx/PureLive`) — latest, unsigned iOS IPA
- Kazumi (`Predidit/Kazumi`) — unsigned iOS IPA
- Kazumi Swift (`LinkPass888/Kazumi-Swift`) — unsigned iOS IPA
- PiliPlus (`bggRGjQaUbCoE/PiliPlus`, upstream) — unsigned iOS IPA
- PiliPlus 海外加速版 (`lemonteaau/PiliPlus`, PiliPlus fork with built-in BTR multi-thread download) — unsigned iOS IPA; same bundle ID as upstream PiliPlus, install one or the other
- YTKACE (`itzzace/ytkace`) — iOS 17+ IPA (YouTube 21.47.6, YTKACE 1.1.9)
- Erosion-CN (`Kianuni/Erosion-CN`) — v1.0.7, keep App Group entitlement when signing
- GestaltX (`huami1314/GestaltX`) — v1.1.1, iOS 27.x MobileGestalt editor
- GestaltEdit (`frs0n/GestaltEdit`) — v2.3.1, iOS 27+, keep App Group entitlement when signing
- Quill (`NuzProjects/Quill`) — v1.4.0-beta3, Feather fork, on-device signing with your own certificate (tracks beta releases)
- Camlo (`Kianuni/Camlo`) — v1.3.4, dynamic lock screen workshop for iOS 26/27, keep App Group entitlement when signing for one-tap direct write

## How sync works

`.github/workflows/sync.yml` runs every 6 hours (00:00, 06:00, 12:00, 18:00 UTC) on `ubuntu-latest`. `scripts/sync.py` asks the GitHub API for each upstream's latest release, picks the iOS `.ipa` asset, and updates `apps.json` when the version or download URL changed. No IPA is downloaded. Public repo, so Actions is free.

If an upstream changes its asset filename, the sync logs `no .ipa asset in latest release` for that app and leaves its old entry alone — check the Actions run log in that case.
