# 1.61 发布记录（2026-12-12）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

- 修复第 9 章回礼电子元件：
  - 回礼的 `common_electronic` 不再调用 `ItemFeatureHelper.SetSecondHand`；
  - 不再带二手标签与 `-50` 价值修正；
  - 可作为普通电子元件使用零件整理器、装入电子零件托盘并进行相关整理/拆解操作。
- 回礼的柜台展示、收下／付 20／拒绝、读档恢复与重复生成保护保持不变；剧情仍保留“从垃圾场捡来并擦干净”的描述。
- 保留 1.60 的剧情交易取消多样限制、SkillTree 兼容与「埃莉诺的协助」拾荒路线收窄。
- 不改路线、选项、目标日、排期或结局；保留 1.60 及更早内容与修复。

不包含：Nexus 1.61 包、本地 `Mods/` 部署；未修改 Workshop 标题或简介。

## 验证

- Release 编译（本地 .NET SDK 8.0.404 运行 `dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `tools/test_runtime_flows.ps1 -Managed 'B:\Probably Stolen_Data\Managed' -ReleaseQA`：全部 PASS；新增回归断言回礼不再带 `SecondHand` 特征。
- `python tools/check_project.py`：通过；四语言各 3,701 键，键集一致。
- `tools/scan_package.ps1`（PowerShell 7，对 `dist/workshop-1.61/EleanorRomance` 与游戏 Managed）：通过（扫描 1,885 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`、`deprecatedCapabilities=[]`）。
- Workshop 包：195 文件，60,720,087 bytes；DLL SHA-256 `C4ABB59F6435F74D2BCDA94B21793B0C08364AA9DE7C15F118C7B08023641301`；ZIP 59,103,884 bytes，SHA-256 `E7BF2C905B863E62D7F9EAEE10317D609DFE24DF4F74B8C8A43D7D41A28D0599`。
- 更新说明：`docs/WORKSHOP_CHANGELOG_1.61.txt`，1,340 bytes，SHA-256 `087D71CDDB3B28602FA4AC91BBBEBAE8BF6207AD8F12D4CA6F48823844EB318A`。

## 发布状态

- 2026-12-12T04:24:40Z（北京时间 2026-12-12 12:24:40）以 content-only 模式更新原条目，`-KeepDescription`，并传入 `-NotesFile docs/WORKSHOP_CHANGELOG_1.61.txt`；Steam 返回 `k_EResultOK`，耗时 5.03 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 60,720,087 bytes，与本地包一致；`time_updated` 1797049480（2026-12-12T04:24:40Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）。
- 简介保持 1.52 时加入的韩语校对致谢（Terrinens），本次未改写；远程简介与发布前逐字一致，SHA-256 `605324CAD7397888DF1966A5BDDC9304CFE82FCE501F91AEFCE78F7DC0E4B098`。
- 证据：`dist/workshop-1.61/`（`release-files.json`、`package.json`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-before.json`、`remote-after.json`、`runtime-release-qa.log`、`project-check.log`）、`dist/EleanorRomance-1.61.zip`。
- 本次未推送 GitHub，未制作 Nexus 1.61 包。
