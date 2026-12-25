#!/usr/bin/env python3
"""Sync apps.json from upstream GitHub Releases. Hourly via Actions.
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
#   "asset_updated" = asset upload date (rolling nightly/latest tags whose tag and
#   download URL never change, e.g. SideStore nightly). Use with "release_tag".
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
        "bundleIdentifier": "opensource.pikapika",
        "repo": "ComicSparks/pikapika",
        "asset_contains": ".ipa",
        "asset_must_contain": "ios_nosign",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "nz.zheha.poki",
        "repo": "JosssphZhou/poki",
        "asset_contains": ".ipa",
        "asset_must_contain": "Poki-external",
        "version_from": "tag",
        "version_pattern": r"Poki-external-([0-9.]+)-",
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
    {
        "bundleIdentifier": "dev.huichen.atlas",
        "repo": "Ckxkx/account-atlas",
        "asset_contains": ".ipa",
        "asset_must_contain": "Atlas.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.kaichuan.bilifast",
        "repo": "KaiC5504/BiliFast",
        "asset_contains": ".ipa",
        "asset_must_contain": "BiliFast-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.local.STV",
        "repo": "my-name-is-alan/iDuanJu",
        "asset_contains": ".ipa",
        "asset_must_contain": "STV-",
        "version_from": "tag",
        "latest_matching_release": True,
    },
    {
        "bundleIdentifier": "com.armsx2.ios",
        "repo": "ARMSX2/ARMSX2",
        "asset_contains": ".ipa",
        "asset_must_contain": "ARMSX2-nightly-",
        "version_from": "tag",
        "latest_matching_release": True,
    },
    {
        "bundleIdentifier": "ryuk2.anoxclan.com",
        "repo": "faroukbmiled/RyukSign",
        "asset_contains": ".ipa",
        "asset_must_contain": "RyukSign.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.wm0104.RepoPocket",
        "repo": "wm0104/RepoPocket",
        "asset_contains": ".ipa",
        "asset_must_contain": "RepoPocket.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.zephyr.breeze",
        "repo": "breeze-project-org/Breeze",
        "asset_contains": ".ipa",
        "asset_must_contain": "Breeze-iOS-v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "mumu.pduola.WQManager",
        "repo": "hseons/WQManager",
        "asset_contains": ".ipa",
        "asset_must_contain": "WQManager-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "io.nekohasekai.screensharing",
        "repo": "nekohasekai/open-screen-sharing",
        "asset_contains": ".ipa",
        "asset_must_contain": "OpenScreenSharing.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "io.nekohasekai.swipt",
        "repo": "swipt-automation/swipt",
        "asset_contains": ".ipa",
        "asset_must_contain": "Swipt.ipa",
        "version_from": "asset_updated",
        "release_tag": "nightly",
    },
    {
        "bundleIdentifier": "com.xitrix.iTorrent2",
        "repo": "XITRIX/iTorrent",
        "asset_contains": ".ipa",
        "asset_must_contain": "iTorrent.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.zarz.mornye",
        "repo": "mornyeapp/Mornye",
        "asset_contains": ".ipa",
        "asset_must_contain": "Mornye-v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "org.spotube.spotube.Spotube",
        "repo": "team-spotube/spotube",
        "asset_contains": ".ipa",
        "asset_must_contain": "Spotube-ios.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "org.moviepilot.app",
        "repo": "jxxghp/MoviePilot-App",
        "asset_contains": ".ipa",
        "asset_must_contain": "MoviePilot-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "app.aidoku.Aidoku",
        "repo": "Aidoku/Aidoku",
        "asset_contains": ".ipa",
        "asset_must_contain": "Aidoku.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.rayc.cilicili",
        "repo": "Rone89/cilicili",
        "asset_contains": ".ipa",
        "asset_must_contain": "bili-release-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.atebits.Tweetie2",
        "repo": "NeoFreeBird/app",
        "asset_contains": ".ipa",
        "asset_must_contain": "NeoFreeBird-sideloaded-Twitter_",
        "version_from": "tag",
        "version_pattern": r"Twitter_[0-9.]+_([0-9.]+)\.ipa",
    },
    {
        "bundleIdentifier": "com.example.HermesEnabler",
        "repo": "pookjw/HermesEnabler",
        "asset_contains": ".ipa",
        "asset_must_contain": "HermesEnabler.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "cz.kolbi.wqfiles",
        "repo": "kolbicz/WQFiles",
        "asset_contains": ".ipa",
        "asset_must_contain": "WQFiles.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.github.cyrilpeng.veneranext",
        "repo": "CyrilPeng/Venera-Next",
        "asset_contains": ".ipa",
        "asset_must_contain": "VeneraNext-ios-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "wiki.qaq.GhostRemote",
        "repo": "owngoal-dev/iGhostVT",
        "asset_contains": ".ipa",
        "asset_must_contain": "GhostRemote-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.nusanx.studio",
        "repo": "optimalabsistem/NusaNX",
        "asset_contains": ".ipa",
        "asset_must_contain": "NusaNX-",
        "version_from": "tag",
        "latest_matching_release": True,
    },
    {
        "bundleIdentifier": "com.xycz.simple-live",
        "repo": "June6699/dart_simple_live",
        "asset_contains": ".ipa",
        "asset_must_contain": "ios_no_sign.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.mori.downloader",
        "repo": "coflyn/Mori",
        "asset_contains": ".ipa",
        "asset_must_contain": "Mori-v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "moye.MeloX",
        "repo": "youshen2/MeloX",
        "asset_contains": ".ipa",
        "asset_must_contain": "MeloX-iOS-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.g8row.photosbackup",
        "repo": "g8row/PhotosBackup",
        "asset_contains": ".ipa",
        "asset_must_contain": "PhotosBackup.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.kdt.livecontainer",
        "repo": "LiveContainer/LiveContainer",
        "asset_contains": ".ipa",
        "asset_must_contain": "LiveContainer+SideStore.ipa",
        "version_from": "asset_updated",
        "release_tag": "nightly",
    },
    {
        "bundleIdentifier": "com.altman.moviepilot",
        "repo": "singleton-altman/MoviePilotLite",
        "asset_contains": ".ipa",
        "asset_must_contain": "ios-v",
        "version_from": "tag",
        "version_pattern": r"ios-v([0-9.]+)-",
    },
    {
        "bundleIdentifier": "pro.areu.rich4",
        "repo": "iam567/rich4-renew-app",
        "asset_contains": ".ipa",
        "asset_must_contain": "rich4-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "app.lightnovel.shelf",
        "repo": "LightNovelShelf/Flutter",
        "asset_contains": ".ipa",
        "asset_must_contain": "app-ios-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "ani.aayush262.dartotsu",
        "repo": "aayush2622/Dartotsu",
        "asset_contains": ".ipa",
        "asset_must_contain": "Dartotsu-iOS-v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.thm.orcaios",
        "repo": "huami1314/orca-ios",
        "asset_contains": ".ipa",
        "asset_must_contain": "Orca-iOS-v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "app.local.iPadn",
        "repo": "mengangs/ipadn",
        "asset_contains": ".ipa",
        "asset_must_contain": "lite-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "dev.ibuilder.app",
        "repo": "Absenti/iBuilder",
        "asset_contains": ".ipa",
        "asset_must_contain": "GameApp-rust-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.moffatman.chan",
        "repo": "moffatman/chan",
        "asset_contains": ".ipa",
        "asset_must_contain": "Chance.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "sb.moe.kumone-ios",
        "repo": "missuo/kumone",
        "asset_contains": ".ipa",
        "asset_must_contain": "Kumone-iOS-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.xuegao.theosmobilecompiler",
        "repo": "yangokok886/dylix",
        "asset_contains": ".ipa",
        "asset_must_contain": "Dylix-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.nuvio.media",
        "repo": "NuvioMedia/NuvioMobile",
        "asset_contains": ".ipa",
        "asset_must_contain": "nuvio-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "nl.jknaapen.fladder",
        "repo": "DonutWare/Fladder",
        "asset_contains": ".ipa",
        "asset_must_contain": "Fladder-iOS-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.yoroin.globalrefresh",
        "repo": "Yoroin/GlobalRefresh-PiP",
        "asset_contains": ".ipa",
        "asset_must_contain": "GlobalRefresh_",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.wqguard.app",
        "repo": "Kianuni/WQGuard",
        "asset_contains": ".ipa",
        "asset_must_contain": "WQGuard_v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.utmapp.UTM",
        "repo": "utmapp/UTM",
        "asset_contains": ".ipa",
        "asset_must_contain": "UTM.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.naine.doer",
        "repo": "moliango/doer",
        "asset_contains": ".ipa",
        "asset_must_contain": "doer-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "io.github.vrcmteam.vrcm",
        "repo": "vrcm-team/VRCM",
        "asset_contains": ".ipa",
        "asset_must_contain": "VRCM-v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.twindesk.ios",
        "repo": "InukaAsith/TwinDesk",
        "asset_contains": ".ipa",
        "asset_must_contain": "TwinDesk.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.mengangs.Cloudn",
        "repo": "mengangs/Cloudn",
        "asset_contains": ".ipa",
        "asset_must_contain": "Cloudn-v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.christianselig.Apollo",
        "repo": "Apollo-Reborn/Apollo-Reborn",
        "asset_contains": ".ipa",
        "asset_must_contain": "GLASS.ipa",
        "version_from": "tag",
        "version_pattern": r"Apollo-Reborn-([0-9.]+)-GLASS",
    },
    {
        "bundleIdentifier": "com.music.bitchord",
        "repo": "maanya145/BitChord-iOS",
        "asset_contains": ".ipa",
        "asset_must_contain": "BitChord-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.aigch.OpenParsec",
        "repo": "NearFrame/OpenParsec",
        "asset_contains": ".ipa",
        "asset_must_contain": "OpenParsec.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.zhangfuhao.wqtoolkit",
        "repo": "MchinaMd57764/WQToolkit",
        "asset_contains": ".ipa",
        "asset_must_contain": "WQToolkit-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.ipaside.escapeos",
        "repo": "pwnapplehat/EscapeOS",
        "asset_contains": ".ipa",
        "asset_must_contain": "EscapeOS-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.neogamelab.neostation",
        "repo": "TarbleFR/RewindBox",
        "asset_contains": ".ipa",
        "asset_must_contain": "RewindBox-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.rushhours.app",
        "repo": "ekomlenovic/rush_hour_ios_android",
        "asset_contains": ".ipa",
        "asset_must_contain": "rush-hours-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.md3music.md3music",
        "repo": "EPXiaohua/MD3Music-iOS",
        "asset_contains": ".ipa",
        "asset_must_contain": "MD3Music-3D-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.stik.stikdebug",
        "repo": "StikDebug/StikDebug",
        "asset_contains": ".ipa",
        "asset_must_contain": "StikDebug-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.llayerlinux.LSX4RuntimeProbe",
        "repo": "lpfoj/lsx4",
        "asset_contains": ".ipa",
        "asset_must_contain": "LSX4-JIT-",
        "version_from": "tag",
        "latest_matching_release": True,
    },
    {
        "bundleIdentifier": "com.suwayomi.tachideskSorayomi",
        "repo": "Suwayomi/Suwayomi-Tsumiru",
        "asset_contains": ".ipa",
        "asset_must_contain": "tsumiru-v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.kuschqin.madeira.steamui",
        "repo": "kuscholar/iDeck",
        "asset_contains": ".ipa",
        "asset_must_contain": "iDeck-",
        "version_from": "tag",
        "include_prerelease": True,
    },
    {
        "bundleIdentifier": "com.husk.app",
        "repo": "Leviidev/Husk",
        "asset_contains": ".ipa",
        "asset_must_contain": "Husk.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.willfaust.madeora",
        "repo": "willfaust/Madeira",
        "asset_contains": ".ipa",
        "asset_must_contain": "Madeira-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "dev.playport.app",
        "repo": "playportdev/playport",
        "asset_contains": ".ipa",
        "asset_must_contain": "Playport-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.aoshuang.manicemu",
        "repo": "Manic-EMU/ManicEMU",
        "asset_contains": ".ipa",
        "asset_must_contain": "ManicEMU.v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.jeetraj.tdrive",
        "repo": "ndgthuan/tdrive",
        "asset_contains": ".ipa",
        "asset_must_contain": "TDrive-v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "dev.linuxrunner.app",
        "repo": "mxhm11cr/LinuxRunner",
        "asset_contains": ".ipa",
        "asset_must_contain": "LinuxRunner-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.SideStore.SideStore",
        "repo": "SideStore/SideStore",
        "asset_contains": ".ipa",
        "asset_must_contain": "SideStore.ipa",
        "version_from": "asset_updated",
        "release_tag": "nightly",
    },
    {
        "bundleIdentifier": "dev.melee.melee-pc.KMT3995P5V",
        "repo": "999sian/melee-pc",
        "asset_contains": ".ipa",
        "asset_must_contain": "Melee-iOS-arm",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.sean.roamcontrol",
        "repo": "seanhowarthdev/Roam-Control",
        "asset_contains": ".ipa",
        "asset_must_contain": "RoamControl-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "wiki.qaq.Asspp",
        "repo": "Lakr233/Asspp",
        "asset_contains": ".ipa",
        "asset_must_contain": "Asspp.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "org.eu.eslzzyl.Pixiv-SwiftUI",
        "repo": "Eslzzyl/Pixiv-SwiftUI",
        "asset_contains": ".ipa",
        "asset_must_contain": "Pixiv-SwiftUI.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.dddevid.musly",
        "repo": "dddevid/Musly",
        "asset_contains": ".ipa",
        "asset_must_contain": "musly-ios.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "org.d2rmobile.app",
        "repo": "d2r-mobile/d2r-mobile",
        "asset_contains": ".ipa",
        "asset_must_contain": "D2RMobile-shell.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.shirox.app",
        "repo": "xibrox/Shirox",
        "asset_contains": ".ipa",
        "asset_must_contain": "Shirox.ipa",
        "version_from": "asset_updated",
        "release_tag": "latest",
    },
    {
        "bundleIdentifier": "com.mak5er.aircard",
        "repo": "Mak5er/AirCard-iOS",
        "asset_contains": ".ipa",
        "asset_must_contain": "AirCard-iOS.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "software.iridium",
        "repo": "intraducine/iridium",
        "asset_contains": ".ipa",
        "asset_must_contain": "Iridium-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "io.github.johnny901901901.applesauce",
        "repo": "0xjohnnydev/Applesauce",
        "asset_contains": "-unsigned.ipa",
        "version_from": "tag",
        "version_pattern": r"Applesauce-iOS-([0-9.]+(?:-[a-z]+)*)-unsigned",
    },
    {
        "bundleIdentifier": "com.makr.orchard",
        "repo": "MakrSas/orchard-ios",
        "asset_contains": "Orchard.ipa",
        "version_from": "tag",
        "latest_matching_release": True,
    },
    {
        "bundleIdentifier": "app.scenebox.SceneBox",
        "repo": "donbytyqi/scenebox",
        "asset_contains": ".ipa",
        "asset_must_not_contain": "tvOS",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.rileytestut.AltStore",
        "repo": "altstoreio/AltStore",
        "asset_contains": "AltStore_Classic_Notarized_",
        "version_from": "tag",  # tag v2.3 -> version 2.3 (IPA internal version is 2.3.1)
    },
    {
        "bundleIdentifier": "com.beans.app",
        "repo": "XIaodou0416/Beans-Music",
        "asset_contains": "Beans-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.ahmedbafkir.dlipa",
        "repo": "AhmedBafkir/DLiPA",
        "asset_contains": "DLiPA_v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "me.oatmealdome.DolphiniOS-njb-patreon-beta",
        "repo": "OatmealDome/dolphin-ios",
        "asset_contains": "Non-Jailbroken.ipa",
        "version_from": "tag",
        "include_prerelease": True,  # all recent releases are betas (v5.0.0b6)
    },
    {
        "bundleIdentifier": "com.mafty.dukex",
        "repo": "MaftyManicEMU/DukeX",
        "asset_contains": "DukeX.v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "dev.twilitrealm.dusk",
        "repo": "TwilitRealm/dusklight",
        "asset_contains": "-ios-arm64.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "app.ehpanda",
        "repo": "EhPanda-Team/EhPanda",
        "asset_contains": "EhPanda-AltStore.ipa",
        "version_from": "tag",  # 3.x split into AltStore/GitHub/SideStore variants; take AltStore
    },
    {
        "bundleIdentifier": "app.fathom.emulator",
        "repo": "Leviidev/Fathom",
        "asset_contains": "Fathom.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "thewonderofyou.Feather",
        "repo": "claration/feather",
        "asset_contains": "Feather.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "novadev.iram-plus",
        "repo": "NexSideloading/iRAM-Plus",
        "asset_contains": "iRAM-Plus.ipa",
        "version_from": "tag",  # stay on stable; experimental 2FA builds are prereleases
    },
    {
        "bundleIdentifier": "com.macxk.KMusic",
        "repo": "Mac-XK/KMusic",
        "asset_contains": ".ipa",
        "version_pattern": r"([0-9]+\.[0-9]+\.[0-9]+)",  # tag is Chinese (歌一刀2.3.0); take version from asset name
    },
    {
        "bundleIdentifier": "com.miguel.psx3ios",
        "repo": "xmiguel911x/PSX3IOS",
        "asset_contains": "-unsigned.ipa",
        "version_from": "tag",
        "include_prerelease": True,  # all recent releases are betas (v0.2.7-beta)
    },
    {
        "bundleIdentifier": "com.ooiua.hongguo.ios",
        "repo": "OOIUa/hongguo-ios",
        "asset_contains": "-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "io.github.ccch1mneyyy.dshgo",
        "repo": "ccch1mneyyy/dsh-Go",
        "asset_contains": "-ios-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.huami.facet",
        "repo": "huami1314/Facet",
        "asset_contains": ".ipa",
        "asset_must_contain": "Facet_",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.sngx.getipa",
        "repo": "sngxpro3/Getipa",
        "asset_contains": ".ipa",
        "asset_must_contain": "Getipa-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.weiranzhang.Hackers",
        "repo": "weiran/Hackers",
        "asset_contains": ".ipa",
        "asset_must_contain": "Hackers.ipa",
        "version_from": "tag",  # tag v5.6.4+175 -> version 5.6.4+175 (same as PureLive 5.8.0+5152)
    },
    {
        "bundleIdentifier": "com.ireloc.ios",
        "repo": "copymuse/iReloc",
        "asset_contains": ".ipa",
        "asset_must_contain": "iReloc-v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "app.altriayu.jellume",
        "repo": "eater-altria/Jellume",
        "asset_contains": ".ipa",
        "asset_must_contain": "-ios-unsigned.ipa",
        "version_from": "tag",
        "version_pattern": r"Jellume-([0-9.]+)-ios-unsigned",  # tag is direct-vX.Y.Z+...; version is in the asset name
    },
    {
        "bundleIdentifier": "MikeMichael225.qBitControl",
        "repo": "Michael-128/qBitControl",
        "asset_contains": ".ipa",
        "asset_must_contain": "qBitControl.ipa",
        "version_from": "tag",
        "version_pattern": r"release-([0-9.]+)",
        "version_pattern_on_tag": True,  # version is in the tag (release-1.4.1), not in the asset name
    },
    {
        "bundleIdentifier": "com.dtl21.Recon-Bolt",
        "repo": "TMaume/Recon-Bolt-Revived",
        "asset_contains": ".ipa",
        "asset_must_contain": "-Widgets.ipa",  # release has NoWidgets and Widgets IPAs; AG tracks the Widgets one
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.lollipopkit.toolbox",
        "repo": "lollipopkit/ServerBox",
        "asset_contains": ".ipa",
        "asset_must_contain": "NoSign.ipa",
        "version_from": "tag",
        "build_version_pattern": r"ServerBox_v\d+\.\d+\.(\d+)_NoSign",
    },
    {
        "bundleIdentifier": "com.epiboly.legado",
        "repo": "Aminark/legado-ios",
        "asset_contains": ".ipa",
        "asset_must_contain": "legado-ios-",
        "version_from": "tag",
        "build_version_pattern": r"-build(\d+)-unsigned",
    },
    {
        "bundleIdentifier": "app.molinete.aerio",
        "repo": "jonzey231/AerioTV",
        "asset_contains": ".ipa",
        "asset_must_contain": "Aerio_iOS_",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.toji.anibee",
        "repo": "sezkc16/anibee",
        "asset_contains": ".ipa",
        "asset_must_contain": "AniBee-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "it.ned.appdb-ios",
        "repo": "n3d1117/appdb",
        "asset_contains": ".ipa",
        "asset_must_contain": "appdb-v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.armsx2.ios.nightly",
        "repo": "ARMSX2/ARMSX2",
        "asset_contains": ".ipa",
        "asset_must_contain": "ARMSX2-nightly-",
        "version_from": "tag",  # nightly releases are prereleases; version is nightly-YYYYMMDD
        "latest_matching_release": True,
    },
    {
        "bundleIdentifier": "com.armsx3.ARMSX3",
        "repo": "ARMSX2/ARMSX3",
        "asset_contains": ".ipa",
        "asset_must_contain": "ARMSX3-",
        "version_from": "tag",  # tag is ios-0.0.5; version is in the asset name; /releases/latest is Android-only, scan recent releases for the iOS one
        "latest_matching_release": True,
        "version_pattern": r"ARMSX3-([0-9.]+)\.ipa",
    },
    {
        "bundleIdentifier": "Lilliana.AzulaApp",
        "repo": "Paisseon/Azula",
        "asset_contains": ".ipa",
        "asset_must_contain": "Azula.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.burbn.instagram",
        "repo": "BandarHL/BHInstagram",
        "asset_contains": ".ipa",
        "asset_must_contain": "bhinsta_sideloaded.ipa",
        "version_from": "tag",  # tag 1.2 is the tool version; laincat showed Instagram version 380.0.0
    },
    {
        "bundleIdentifier": "thebaselab.VS-Code",
        "repo": "thebaselab/codeapp",
        "asset_contains": ".ipa",
        "asset_must_contain": "Code.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.cupo.x",
        "repo": "kbykb/CupO-X",
        "asset_contains": ".ipa",
        "asset_must_contain": "CupO-X-v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "net.sourceloc.DebToIPA",
        "repo": "sourcelocation/DebToIPA",
        "asset_contains": ".ipa",
        "asset_must_contain": "DebToIPA-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.flectar.mail",
        "repo": "flectar/mail",
        "asset_contains": ".ipa",
        "asset_must_contain": "flectar-mail-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.henge.app",
        "repo": "Leviidev/Henge",
        "asset_contains": ".ipa",
        "asset_must_contain": "Henge.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "org.ipawatch.app",
        "repo": "ahalotaibi/IPA-Watch",
        "asset_contains": ".ipa",
        "asset_must_contain": "IPA-Watch-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "app.ish.iSH",
        "repo": "ish-app/ish",
        "asset_contains": ".ipa",
        "asset_must_contain": "iSH.ipa",
        "version_from": "tag",  # all recent releases are prereleases (builds/NNN); version is the build number
        "include_prerelease": True,
        "version_pattern": r"builds/(\d+)",
        "version_pattern_on_tag": True,
    },
    {
        "bundleIdentifier": "Lolendor.LBox",
        "repo": "Lolendor/LBox",
        "asset_contains": ".ipa",
        "asset_must_contain": "LBox.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.pilipala.marcoMovie",
        "repo": "Pilipala9919/MarcoMovie",
        "asset_contains": ".ipa",
        "asset_must_contain": "ios-iphone-ipad-unsigned.ipa",
        "version_from": "tag",  # tag is ios-v0.8.17; version is in the asset name; /releases/latest is Android-only, scan recent releases for the iOS one; pin the iphone-ipad variant (the ios14 one is bigger and would win the largest-file pick)
        "latest_matching_release": True,
        "version_pattern": r"MarcoMovie-([0-9.]+)-ios",
    },
    {
        "bundleIdentifier": "com.example.Mirarr",
        "repo": "mirarr-app/mirarr",
        "asset_contains": ".ipa",
        "asset_must_contain": "mirarr.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.powen.ModMyIPA",
        "repo": "powenn/ModMyIPA",
        "asset_contains": ".ipa",
        "asset_must_contain": "ModMyIPA-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.guohuiyuan.musicdl",
        "repo": "guohuiyuan/go-music-dl",
        "asset_contains": ".ipa",
        "asset_must_contain": "music-dl-ios-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "dev.margbug.mydouyin.ios",
        "repo": "margbug01/MyDouyin",
        "asset_contains": ".ipa",
        "asset_must_contain": "mydouyin-ios-",
        "version_from": "tag",  # tag is mobile-v0.4.6; version is in the asset name; /releases/latest is desktop-only, scan recent releases for the iOS one
        "latest_matching_release": True,
        "version_pattern": r"mydouyin-ios-([0-9.]+)-unsigned",
    },
    {
        "bundleIdentifier": "com.laincat.nekularity",
        "repo": "laincat/Nekularity",
        "asset_contains": ".ipa",
        "asset_must_contain": "Nekularity.ipa",
        "version_from": "tag",  # newest releases are betas (0.5.2-beta.1 > stable 0.5.1)
        "include_prerelease": True,
    },
    {
        "bundleIdentifier": "dev.faizandurrani.moe.paperback.app",
        "repo": "Paperback-iOS/app",
        "asset_contains": ".ipa",
        "asset_must_contain": "Paperback.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.github.pacalini.picaComic",
        "repo": "ccbkv/PicaComic",
        "asset_contains": ".ipa",
        "asset_must_contain": "PicaComic-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "moye.PicaX",
        "repo": "youshen2/PicaX",
        "asset_contains": ".ipa",
        "asset_must_contain": "PicaX-unsigned.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "me.ssus.placard",
        "repo": "frs0n/placard",
        "asset_contains": ".ipa",
        "asset_must_contain": "placard-v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.jevon.pocket8",
        "repo": "jevonlipsey/pico-ios",
        "asset_contains": ".ipa",
        "asset_must_contain": "pocket8.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "net.kdt.pojavlauncher",
        "repo": "PojavLauncherTeam/PojavLauncher_iOS",
        "asset_contains": ".ipa",
        "asset_must_contain": "net.kdt.pojavlauncher-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "org.ppsspp.ppsspp",
        "repo": "hrydgard/ppsspp",
        "asset_contains": ".ipa",
        "asset_must_contain": "PPSSPP-iOS-v",
        "version_from": "tag",  # tag v2.0.1; laincat showed internal version 20000.1.0
    },
    {
        "bundleIdentifier": "org.provenance-emu.provenance",
        "repo": "Provenance-Emu/Provenance",
        "asset_contains": ".ipa",
        "asset_must_contain": "Provenance.ipa",
        "version_from": "tag",  # 3.3.1 is a prerelease; scan recent releases for the newest Provenance.ipa
        "latest_matching_release": True,
    },
    {
        "bundleIdentifier": "org.provenance-emu.provenance.alpha",
        "repo": "Provenance-Emu/Provenance",
        "asset_contains": ".ipa",
        "asset_must_contain": "Provenance-iOS-NoExtensions.ipa",
        "version_from": "asset_updated",  # rolling alpha release; version is the asset upload date
        "release_tag": "alpha",
    },
    {
        "bundleIdentifier": "com.reelflow.app",
        "repo": "Darklessing/ReelFlow",
        "asset_contains": ".ipa",
        "asset_must_contain": "ReelFlow-v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.minh-ton.Reynard",
        "repo": "minh-ton/reynard-browser",
        "asset_contains": ".ipa",
        "asset_must_contain": "Reynard.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "io.s2arm.games",
        "repo": "jhaizhou-ops/S2Arm",
        "asset_contains": ".ipa",
        "asset_must_contain": "S2Arm.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "tv.twitch",
        "repo": "gunnerkidBT/TwitchAdBlock",
        "asset_contains": ".ipa",
        "asset_must_contain": "TwitchAdBlock-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.utmapp.UTM-SE",
        "repo": "utmapp/UTM",
        "asset_contains": ".ipa",
        "asset_must_contain": "UTM-SE.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.github.wgh136.venera.prime",
        "repo": "venera-app/venera-prime",
        "asset_contains": ".ipa",
        "asset_must_contain": "venera-prime-ios-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.github.kiastr.venera-ssr",
        "repo": "Kiastr/Venera-SSR",
        "asset_contains": ".ipa",
        "asset_must_contain": "Venera-SSR-v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "io.github.kyosee.venera",
        "repo": "Kyosee/VeneraX",
        "asset_contains": ".ipa",
        "asset_must_contain": "VeneraX-ios-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "app.vesper",
        "repo": "DjangoCustard225/Vesper",
        "asset_contains": ".ipa",
        "asset_must_contain": "Vesper.ipa",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "stream.yattee.app",
        "repo": "yattee/yattee",
        "asset_contains": ".ipa",
        "asset_must_contain": "-iOS.ipa",
        "version_from": "tag",  # newest releases are betas (2.0.0-beta.278); -iOS.ipa excludes the tvOS asset
        "include_prerelease": True,
    },
    {
        "bundleIdentifier": "com.yingshib.xg",
        "repo": "Xanerix/guoapp",
        "asset_contains": ".ipa",
        "asset_must_contain": "guoapp-",
        "version_from": "tag",  # tag is app-v2.0.6-118; version is in the asset name; 2.0.7 lives in the app-pre-release prerelease
        "version_pattern": r"guoapp-([0-9.]+)\+",
    },
    {
        "bundleIdentifier": "org.welt.Leedgram",
        "repo": "mrdrvt99/Telegram",
        "asset_contains": ".ipa",
        "asset_must_contain": "Leadgram_",
        "version_from": "tag",
        "version_pattern": r"Leadgram_([0-9.]+)\.ipa",
        "latest_matching_release": True,
    },
    {
        "bundleIdentifier": "com.linkpass888.airbeep",
        "repo": "LinkPass888/AirBeep",
        "asset_contains": ".ipa",
        "asset_must_contain": "airbeep-v",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.imxieyi.andarium",
        "repo": "imxieyi/Kernarium",
        "asset_contains": ".ipa",
        "asset_must_contain": "Andarium-",
        "version_from": "tag",  # tag andarium-1.3; version is in the asset name
        "version_pattern": r"Andarium-([0-9.]+)",
    },
    {
        "bundleIdentifier": "com.pxx917144686.App",
        "repo": "pxx917144686/APP",
        "asset_contains": ".ipa",
        "asset_must_contain": "APP_",
        "version_from": "tag",  # tag has no v prefix: 3.3.1
    },
    {
        "bundleIdentifier": "dev.bilisail.bilisail",
        "repo": "CKopoer/BiliSail",
        "asset_contains": ".ipa",
        "asset_must_contain": "BiliSail-",
        "version_from": "tag",  # tag v1.3.4+1; version drops the +N build suffix, as the entry already does
        "version_pattern": r"BiliSail-([0-9.]+)",
    },
    {
        "bundleIdentifier": "com.hanlinzhou.SameDeviceCarPlayPoC",
        "repo": "xmz28/CarWithin",
        "asset_contains": ".ipa",
        "asset_must_contain": "CarWithin-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.iky.dsmgr",
        "repo": "kuroyukihime0/DSMgr",
        "asset_contains": ".ipa",
        "asset_must_contain": "DSMgr-",
        "version_from": "tag",  # latest release v1.8.9 has no .ipa yet; take the newest release that has one
        "latest_matching_release": True,
    },
    {
        "bundleIdentifier": "io.github.emupc.EmuPC",
        "repo": "yabdelsa2862-lab/EmuPC",
        "asset_contains": ".ipa",
        "asset_must_contain": "EmuPC-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.hghubx.app",
        "repo": "zxsos/HGhubX",
        "asset_contains": ".ipa",
        "asset_must_contain": "HGhubX_",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.chrismack.locus",
        "repo": "ChrisMack32/Locus",
        "asset_contains": ".ipa",
        "asset_must_contain": "Locus-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.duke486.pixez.ipad",
        "repo": "Duke486/PixAP",
        "asset_contains": ".ipa",
        "asset_must_contain": "PixAP-",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.silverphase.editor",
        "repo": "akinal5765-byte/Silverphase",
        "asset_contains": ".ipa",
        "asset_must_contain": "Silverphase-",
        "version_from": "tag",  # iOS .ipa line stops at v1.1.1; newer releases are macOS-only or prereleases with no .ipa
        "latest_matching_release": True,
    },
    {
        "bundleIdentifier": "com.ishtiaqsyed.StatsForIOS",
        "repo": "ishtiaq156/stats",
        "asset_contains": ".ipa",
        "asset_must_contain": "Stats-v",
        "version_from": "tag",  # tag v0.3.27, asset carries the real version 0.3.18; /releases/latest points at v0.3.24 with no .ipa
        "version_pattern": r"Stats-v([0-9.]+)-iOS",
        "latest_matching_release": True,
    },
    {
        "bundleIdentifier": "com.hammerandchisel.discord",
        "repo": "marioparaschiv/unbound",
        "asset_contains": ".ipa",
        "asset_must_contain": "Unbound.ipa",
        "version_from": "asset_updated",  # rolling loader-latest release; asset upload date is the version, like SideStore nightly
        "release_tag": "loader-latest",
    },
    {
        "bundleIdentifier": "com.huami.wclab",
        "repo": "huami1314/WCLab",
        "asset_contains": ".ipa",
        "asset_must_contain": "WCLab_",
        "version_from": "tag",
    },
    {
        "bundleIdentifier": "com.mcxen.ZFeed",
        "repo": "mcxen/ZFeed",
        "asset_contains": ".ipa",
        "asset_must_contain": "zfeed-v",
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
    failures = []  # API errors: make the Actions run red instead of silently green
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
            elif rule.get("release_tag"):
                # Rolling release: fetch the release object by its stable tag
                # (nightly/latest); the object is reused and assets are replaced.
                release = gh_get(f"https://api.github.com/repos/{rule['repo']}/releases/tags/{rule['release_tag']}")
                asset = pick_asset(release, rule)
            else:
                release = gh_get(f"https://api.github.com/repos/{rule['repo']}/releases/latest")
                asset = pick_asset(release, rule)
        except Exception as e:
            print(f"skip {rule['repo']}: API failed: {e}", file=sys.stderr)
            failures.append(f"{rule['repo']}: {e}")
            continue
        if asset is None:
            print(f"skip {rule['repo']}: no .ipa asset in latest release", file=sys.stderr)
            continue
        tag = (release.get("tag_name") or "").strip()
        version = tag[1:] if tag.startswith("v") else tag
        if rule.get("version_from") == "asset_updated":
            # Rolling release: tag and download URL never change; the asset is
            # re-uploaded on every rebuild, so its upload date is the version.
            version = (asset.get("updated_at") or "")[:10]
        # Quill-style tags: v1.3.9-build176 -> version 1.3.9, buildVersion 176
        m = re.match(r"^(.*)-build(\d+)$", version)
        if m:
            version = m.group(1)
            app["buildVersion"] = m.group(2)
        # Filename-derived version: tag is the plugin/tweak version, not the
        # app version (BiliSponsorBlock host version, YouProEXTRA YouTube version).
        if rule.get("version_pattern"):
            m = re.search(rule["version_pattern"], asset["name"])
            if not m and rule.get("version_pattern_on_tag"):
                # e.g. qBitControl: the version is in the tag (release-1.4.1),
                # not in the asset name (qBitControl.ipa).
                m = re.search(rule["version_pattern"], tag)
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
        if rule.get("version_from") == "asset_updated":
            # The rolling release object itself is old (e.g. SideStore nightly
            # was created in 2023); the asset upload date is the real build date.
            date = asset.get("updated_at") or date
        url = asset["browser_download_url"]
        size = asset.get("size")
        if app.get("version") == version and app.get("downloadURL") == url:
            continue
        # No downgrades: upstream sometimes deletes/re-creates releases, so
        # "latest" can briefly point at an older one (TwinDesk 3.3.2 -> 3.3.1).
        if date and app.get("versionDate") and date < app["versionDate"]:
            print(f"skip {rule['repo']}: upstream {version} ({date}) is older than {app.get('version')} ({app['versionDate']}), not downgrading", file=sys.stderr)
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
    if failures:
        print(f"{len(failures)} source(s) failed:", file=sys.stderr)
        for f in failures:
            print(f"  - {f}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
