# 1.60 发布记录（2026-12-12）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

- 移除本 MOD 全部剧情交易客户的原生 `SetVariety()`：
  - 同一商品可连续出售，直到顾客预算耗尽；
  - 不再触发“同类只能买一次”的多样买家限制；
  - 不再附加 `varietyBuyerBonus` 的临时价格系数。
- SkillTree 兼容：
  - 剧情客户不再暴露 `isRequireVariety`，其「口才-百货」满级不会再把本 MOD 的日用品剧情买家替换成普通星际客；
  - 删除了此前只为该冲突添加的临时队列补丁及其测试。
- 拾荒协助：
  - 「埃莉诺的协助」只保留在普通恋爱线；
  - 排除侍从线历史、后宫线和革命军线；
  - 旧 Route 0 已解锁存档仍保留兼容。
- 不改剧情文本、路线、选项、目标日、排期或结局；保留 1.59 及更早内容与修复。

不包含：Nexus 1.60 包、本地 `Mods/` 部署；未修改 Workshop 标题或简介；本次未推送 GitHub。

## 验证

- Release 编译（本地 .NET SDK 8.0.404 运行 `dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `tools/test_runtime_flows.ps1 -Managed 'B:\Probably Stolen_Data\Managed' -ReleaseQA`：全部 PASS。
- `python tools/check_project.py`：通过；四语言各 3,701 键，键集一致。
- `tools/scan_package.ps1`（PowerShell 7，对 `dist/workshop-1.60/EleanorRomance` 与游戏 Managed）：通过（扫描 1,885 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`、`deprecatedCapabilities=[]`）。
- Workshop 包：195 文件，60,719,555 bytes；DLL SHA-256 `AB05626486BD792712E4DC36FC1224CF43B9E3B02603DB0F7F793684F6426F37`；ZIP 59,103,709 bytes，SHA-256 `F8C4BE3774B9C08D5E014783B05C38FCC67C066C07BBD4462F3B56EC9E7732B2`。

## 发布状态

- 2026-12-12T04:15:45Z（北京时间 2026-12-12 12:15:45）以 content-only 模式更新原条目，`-KeepDescription`，未传 `-NotesFile`；Steam 返回 `k_EResultOK`，耗时 5.03 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 60,719,555 bytes，与本地包一致；`time_updated` 1797048945（2026-12-12T04:15:45Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）。
- 简介保持 1.52 时加入的韩语校对致谢（Terrinens），本次未改写；远程简介与发布前逐字一致，SHA-256 `605324CAD7397888DF1966A5BDDC9304CFE82FCE501F91AEFCE78F7DC0E4B098`。
- 证据：`dist/workshop-1.60/`（`release-files.json`、`package.json`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-before.json`、`remote-after.json`、`runtime-release-qa.log`、`project-check.log`）、`dist/EleanorRomance-1.60.zip`。
