#!/usr/bin/env python3
"""Sync apps.json from upstream GitHub Releases. Every 6 hours via Actions.
Reads GitHub API /repos/{owner}/{repo}/releases/latest, picks the .ipa asset
by rule, and updates apps.json in place. Only writes when something changed.
No IPA is downloaded. Uses GITHUB_TOKEN from the environment when present.
"""
import json
import os
import re
import sys
import urllib.request

APPS_JSON = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "apps.json")

# repo, asset picker, version source
# version_from: "tag" = release tag stripped of leading v, "ytkace" = tweak tag vX.Y.Z
# asset: substring that must be in the asset name, plus .ipa suffix
TRACKED = [
    {
        "bundleIdentifier": "com.mystyle.purelive.liu",
        "repo": "wzgrx/PureLive",
        "asset_contains": "-ios-unsigned.ipa",
        "version_from": "pubspec",  # tag is vX.Y.Z, asset is PureLive-X.Y.Z-<build>-ios-unsigned.ipa
    },
    {
        "bundleIdentifier": "com.example.kazumi",
        "repo": "Predidit/Kazumi",
        "asset_contains": "_no_sign.ipa",
        "asset_must_contain": "Kazumi_ios_",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.linkpass.kazumi",
        "repo": "LinkPass888/Kazumi-Swift",
        "asset_contains": "_no_sign.ipa",
        "asset_must_contain": "Kazumi_ios_",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.example.piliplus",
        "name": "PiliPlus",
        "repo": "bggRGjQaUbCoE/PiliPlus",
        "asset_contains": ".ipa",
        "asset_must_contain": "PiliPlus_ios_",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.example.piliplus",
        "name": "PiliPlus 海外加速版",
        "repo": "lemonteaau/PiliPlus",
        "asset_contains": ".ipa",
        "asset_must_contain": "PiliPlus-custom-ios-unsigned.ipa",
        "version_from": "tag",  # tag v2.2.1-fork.5870 -> version 2.2.1-fork.5870
    },
    {
        "bundleIdentifier": "com.google.ios.youtube",
        "name": "YTKACE",
        "repo": "itzzace/ytkace",
        "asset_contains": ".ipa",
        "asset_must_not_contain": "iOS16",
        "version_from": "tag",  # tag v1.1.9; YouTube version is in the asset name
    },
    {
        "bundleIdentifier": "com.jbdotparty.Erosion",
        "repo": "Kianuni/Erosion-CN",
        "asset_contains": ".ipa",
        "asset_must_contain": "Erosion_",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.huami.gestultx",
        "repo": "huami1314/GestaltX",
        "asset_contains": ".ipa",
        "asset_must_contain": "GestaltX_",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "me.ssus.gestaltedit",
        "repo": "frs0n/GestaltEdit",
        "asset_contains": "-unsigned.ipa",
        "asset_must_contain": "GestaltEdit-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "dev.madebynuz.dev.feather",
        "repo": "NuzProjects/Quill",
        "asset_contains": ".ipa",
        "asset_must_contain": "Quill.ipa",
        "version_from": "tag",  # tag v1.3.9-build176 -> version 1.3.9, buildVersion 176
        "include_prerelease": True,  # track beta releases, not just latest stable
    },
    {
        "bundleIdentifier": "com.kianuni.Camlo",
        "repo": "Kianuni/Camlo",
        "asset_contains": ".ipa",
        "asset_must_contain": "Camlo_",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "org.animeko.animeko",
        "repo": "open-ani/animeko",
        "asset_contains": ".ipa",
        "asset_must_contain": "ani-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "app.anich",
        "repo": "Sle2p/AniCh",
        "asset_contains": ".ipa",
        "asset_must_contain": "anich-ios-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.ligg.animeflow",
        "repo": "openAnimeFlow/AnimeFlow",
        "asset_contains": ".ipa",
        "asset_must_contain": "AnimeFlow-ios-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "ani.baka",
        "repo": "AniBakaBaka/AniBaka",
        "asset_contains": ".ipa",
        "asset_must_contain": "-ios-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.github.lingyan000.fluxdo",
        "repo": "Lingyan000/fluxdo",
        "asset_contains": ".ipa",
        "asset_must_contain": "fluxdo-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.liuliuya.PiliNative",
        "repo": "liuliuya2333/LiLite",
        "asset_contains": ".ipa",
        "asset_must_contain": "LiLite-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "me.rrmm.douduo",
        "repo": "81199000/DouDuo",
        "asset_contains": ".ipa",
        "asset_must_contain": "DouDuo-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "me.rrmm.hongguo",
        "repo": "81199000/GuoDuo",
        "asset_contains": ".ipa",
        "asset_must_contain": "GuoDuo-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.coolapk.desktop",
        "repo": "coolapk-desktop/coolapk-desktop",
        "asset_contains": ".ipa",
        "asset_must_contain": "-ios-arm64-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "app.asxw.s001.ios",
        "repo": "AsrielXuwu/swift-c001apk",
        "asset_contains": ".ipa",
        "asset_must_contain": "Swift-C001APK-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "dev.infinityf4p.tiebapure",
        "repo": "infinityf4p/TiebaPure-iOS",
        "asset_contains": ".ipa",
        "asset_must_contain": "TiebaPure-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.huamu013.ZhihuMinusMinus",
        "repo": "huamurui/zhihu-minus-minus",
        "asset_contains": ".ipa",
        "asset_must_contain": "zhihu-minus-minus-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.verback.YTLite",
        "repo": "verback2308/Opaline",
        "asset_contains": ".ipa",
        "asset_must_contain": "Opaline_",
        "version_from": "tag",  # tag has no v prefix: 1.12.0
    },
    {
        "bundleIdentifier": "tv.danmaku.bilianime",
        "repo": "lcmovie/BiliSponsorBlock-ios",
        "asset_contains": ".ipa",
        "asset_must_contain": "BiliSponsorBlock",
        "version_pattern": r"bili-([0-9.]+)-BiliSponsorBlock",
    },
    {
        "bundleIdentifier": "com.suversal.wrappin",
        "repo": "suversal/WrapPin",
        "asset_contains": ".ipa",
        "asset_must_contain": "WrapPin-Standard-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "org.zhaohe.MiniWatts",
        "repo": "ResistanceTo/MiniWatts",
        "asset_contains": ".ipa",
        "asset_must_contain": "MiniWatts-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.hupux.HupuX",
        "repo": "bidabrain/hupuX",
        "asset_contains": ".ipa",
        "asset_must_contain": "HupuX-unsigned.ipa",
        "version_from": "tag",
    },
]


def gh_get(url):
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "app-collection-sync",
    })
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def pick_asset(release, rule):
    assets = [a for a in release.get("assets", []) if a["name"].endswith(".ipa")]
    cands = []
    for a in assets:
        name = a["name"]
        if rule.get("asset_contains") and rule["asset_contains"] not in name:
            continue
        if rule.get("asset_must_contain") and rule["asset_must_contain"] not in name:
            continue
        if rule.get("asset_must_not_contain") and rule["asset_must_not_contain"] in name:
            continue
        cands.append(a)
    if not cands:
        return None
    # Prefer the largest file when several match (full IPA over stub).
    cands.sort(key=lambda a: a.get("size", 0), reverse=True)
    return cands[0]


def main():
    with open(APPS_JSON, encoding="utf-8") as f:
        doc = json.load(f)
    by_bundle = {a["bundleIdentifier"]: a for a in doc["apps"]}
    by_key = {(a["bundleIdentifier"], a["name"]): a for a in doc["apps"]}
    changed = False
    for rule in TRACKED:
        bundle = rule["bundleIdentifier"]
        # Same bundle ID can appear twice (PiliPlus upstream + BTR fork):
        # rules with "name" match by (bundleIdentifier, name).
        app = by_key.get((bundle, rule["name"])) if rule.get("name") else by_bundle.get(bundle)
        if app is None:
            print(f"skip {bundle}: not in apps.json", file=sys.stderr)
            continue
        try:
            if rule.get("latest_matching_release"):
                # Repo hosts several rolling variant releases (YouProEXTRA):
                # /releases/latest may point at another variant. Scan recent
                # releases and take the newest by publish date with a match.
                releases = gh_get(f"https://api.github.com/repos/{rule['repo']}/releases?per_page=10")
                cands = []
                for rel in releases or []:
                    a = pick_asset(rel, rule)
                    if a is not None:
                        cands.append((rel.get("published_at") or "", rel, a))
                if not cands:
                    print(f"skip {rule['repo']}: no .ipa asset in recent releases", file=sys.stderr)
                    continue
                cands.sort(key=lambda t: t[0], reverse=True)
                _, release, asset = cands[0]
            elif rule.get("include_prerelease"):
                # newest release overall, beta or stable (list is newest-first)
                releases = gh_get(f"https://api.github.com/repos/{rule['repo']}/releases?per_page=5")
                release = releases[0] if releases else None
                if release is None:
                    print(f"skip {rule['repo']}: no releases", file=sys.stderr)
                    continue
                asset = pick_asset(release, rule)
            else:
                release = gh_get(f"https://api.github.com/repos/{rule['repo']}/releases/latest")
                asset = pick_asset(release, rule)
        except Exception as e:
            print(f"skip {rule['repo']}: API failed: {e}", file=sys.stderr)
            continue
        if asset is None:
            print(f"skip {rule['repo']}: no .ipa asset in latest release", file=sys.stderr)
            continue
        tag = (release.get("tag_name") or "").strip()
        version = tag[1:] if tag.startswith("v") else tag
        # Quill-style tags: v1.3.9-build176 -> version 1.3.9, buildVersion 176
        m = re.match(r"^(.*)-build(\d+)$", version)
        if m:
            version = m.group(1)
            app["buildVersion"] = m.group(2)
        # Filename-derived version: tag is the plugin/tweak version, not the
        # app version (BiliSponsorBlock host version, YouProEXTRA YouTube version).
        if rule.get("version_pattern"):
            m = re.search(rule["version_pattern"], asset["name"])
            if m:
                version = m.group(1)
        if rule.get("build_version_pattern"):
            m = re.search(rule["build_version_pattern"], asset["name"])
            if m:
                app["buildVersion"] = m.group(1)
        # YTKACE: keep tweak version as version, YouTube version as buildVersion
        if rule.get("repo") == "itzzace/ytkace":
            # asset name: YTKACE_1.1.9_YouTube_21.47.6.ipa
            parts = asset["name"].replace(".ipa", "").split("_")
            # ["YTKACE", "1.1.9", "YouTube", "21.47.6"]
            if len(parts) >= 4:
                version = parts[1]
                app["buildVersion"] = parts[3]
        date = release.get("published_at") or asset.get("updated_at") or ""
        url = asset["browser_download_url"]
        size = asset.get("size")
        if app.get("version") == version and app.get("downloadURL") == url:
            continue
        print(f"update {bundle}: {app.get('version')} -> {version} ({url})")
        app["version"] = version
        app["versionDate"] = date
        app["downloadURL"] = url
        if size:
            app["size"] = size
        desc = (release.get("body") or "").strip()
        entry = {
            "version": version,
            "date": date,
            "downloadURL": url,
            "localizedDescription": desc[:4000] if desc else app.get("localizedDescription", ""),
        }
        if size:
            entry["size"] = size
        if app.get("buildVersion"):
            entry["buildVersion"] = app["buildVersion"]
        if app.get("minOSVersion"):
            entry["minOSVersion"] = app["minOSVersion"]
        versions = app.setdefault("versions", [])
        versions = [v for v in versions if v.get("version") != version]
        versions.insert(0, entry)
        app["versions"] = versions[:5]
        changed = True
    if changed:
        with open(APPS_JSON, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print("apps.json updated")
    else:
        print("apps.json already up to date")


if __name__ == "__main__":
    main()
