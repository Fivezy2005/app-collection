# App Collection

个人的 AltStore / SideStore / Feather 源，共 109 个应用，每小时自动同步上游最新版本。

在签名工具里添加源地址：

```
https://raw.githubusercontent.com/Fivezy2005/app-collection/main/apps.json
```

应用清单见 [apps.json](apps.json)。

## 同步方式

`.github/workflows/sync.yml` 每小时整点（UTC）在 `ubuntu-latest` 上运行 `scripts/sync.py`：

1. 通过 GitHub API 读取每个上游仓库的最新 release。
2. 选出 iOS `.ipa` 资源，版本或下载地址有变化时更新 `apps.json`。
3. 有变化才提交，不下载 IPA。

GitHub 的定时任务高峰期可能延迟或跳过，实际间隔不一定严格为 1 小时。

上游改了 ipa 文件名时，日志会出现 `no .ipa asset in latest release`，该应用保留旧条目，需到 Actions 日志里排查。

## 注意

- 同 Bundle ID 的应用（如 PiliPlus 与 PiliPlus 海外加速版）只能装其一。
- 部分应用签名时需保留 App Group entitlement，详见各应用的说明。
