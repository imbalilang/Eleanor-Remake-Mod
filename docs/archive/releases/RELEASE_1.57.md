# 1.57 发布记录（2026-12-05）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

- 侍从线日常收购来访改为 5 件随机货批，支持整批 30% 折扣（七折），同时保留零买；交易提示四语言同步。
- 侍从、后宫与革命军线的卖家来访扩充为 4-5 件货批：章节卖家 4 件，日常收购、侍从 A3C1、后宫 dv08 为 5 件；可零买，也可按原生批发价整批结算。
- 新增统一 `StockCounter` 落货：
  - 每件货使用独立收据，柜台满、读档或部分放置后重试只补未放下的货；
  - 已抽取的随机货品会保存，重试不重抽；
  - 已放下的货不会重复生成；
  - 未知货表抽取回退到安全物品。
- 兼容旧版已经发放过的侍从日常货批收据，避免升级后重复补货。
- 不改主线剧情、路线、目标日、排期或结局；保留 1.56 画像类型与表情更新、1.55 王尔德流程与 CG 多语言、1.54 闭店 CG 入店及更早内容与修复。

不包含：Nexus 1.57 包、本地 `Mods/` 部署；未修改 Workshop 标题或简介。

## 验证

- Release 编译（本地 .NET SDK 8.0.404 运行 `dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `tools/test_runtime_flows.ps1 -Managed 'B:\Probably Stolen_Data\Managed' -ReleaseQA`：全部 PASS；新增覆盖卖家货批数量、章节卖家四件货、侍从日常七折批发、逐件抽取与部分放置重试、旧收据兼容。
- `python tools/check_project.py`：通过；四语言各 3,693 键，键集一致。
- `tools/scan_package.ps1`（PowerShell 7，对 `dist/workshop-1.57/EleanorRomance` 与游戏 Managed）：通过（扫描 1,875 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`、`deprecatedCapabilities=[]`）。
- Workshop 包：280 文件，68,393,770 bytes；DLL SHA-256 `39A0524AC4C21D9D3DB91642CB4E15DBAE4B82A61B7488265D168B3BFD71CF02`；ZIP 66,791,621 bytes，SHA-256 `0405A3D5C9C4351E9263D00B6F56FF57324C5E0DDFE58E3CB4BF2AD04D08440A`。

## 发布状态

- 2026-12-05T05:38:29Z（北京时间 2026-12-05 13:38:29）以 content-only 模式更新原条目，`-KeepDescription`，未传 `-NotesFile`；Steam 返回 `k_EResultOK`，耗时 15.04 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 68,393,770 bytes，与本地包一致；`time_updated` 1796449109（2026-12-05T05:38:29Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）。
- 简介保持 1.52 时加入的韩语校对致谢（Terrinens），本次未改写；远程简介与发布前逐字一致，SHA-256 `605324CAD7397888DF1966A5BDDC9304CFE82FCE501F91AEFCE78F7DC0E4B098`。
- 证据：`dist/workshop-1.57/`（`release-files.json`、`package.json`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-before.json`、`remote-after.json`、`runtime-release-qa.log`、`project-check.log`）、`dist/EleanorRomance-1.57.zip`。
- GitHub：本次同步 1.57 源码、测试、四语言与发布记录。Nexus 1.57 未打包或上传。
