# 1.58 发布记录（2026-12-10）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

- 表情资源整理：
  - 只保留当前有匹配立绘的服装表情；移除 84 张不再使用的高清/常规表情贴图，并更新剩余表情与 `PortraitsHD/index.csv`。
  - 移除莉迪亚、索菲娅等已无对应表情立绘的标签与映射，改用当前可用表情或默认立绘。
- CG 表情提示：
  - `tools/build_expressions.py` 新增校验：每一条表情提示必须落在对应 CG 台词的索引范围内，且不能指向旁白、店主等没有立绘的说话人。
  - 按实际台词重新整理 `cg_expressions_v1.json`，避免错位表情。
- 侍从线礼服时序：
  - A2C1 在围裙筹备完成前保持拾荒装；A3C2、A3C3、A4C1 使用常服。
  - 红金礼服只在 A4C3 晚会揭示时首次出现，并新增两句揭示对白。
  - 读档恢复时按场景恢复正确服装，包括礼服揭示场景。
- 婚礼改用埃莉诺的亲密私服立绘；A3C1 等前置场景将“礼服”改为“试唱服/行头”。
- 四语言键集增至 3,695；不改路线、目标日、排期或结局，保留 1.57 及更早内容与修复。

不包含：Nexus 1.58 包、本地 `Mods/` 部署；未修改 Workshop 标题或简介。

## 验证

- Release 编译（本地 .NET SDK 8.0.404 运行 `dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `tools/test_cg_night_flows.ps1`：全部 PASS，覆盖礼服揭示、表情槽位与读档服装恢复。
- `tools/test_mother_portraits.ps1`：全部 PASS。
- `tools/test_cg_chapter_flows.ps1`：全部 PASS。
- `tools/test_runtime_flows.ps1 -Managed 'B:\Probably Stolen_Data\Managed' -ReleaseQA`：全部 PASS。
- `python tools/check_project.py`：通过；四语言各 3,695 键，键集一致。
- `tools/scan_package.ps1`（PowerShell 7，对 `dist/workshop-1.58/EleanorRomance` 与游戏 Managed）：通过（扫描 1,877 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`、`deprecatedCapabilities=[]`）。
- Workshop 包：195 文件，60,710,475 bytes；DLL SHA-256 `CF98A99ED376BB3C468012CC63ADF8FBC2478F9AB2702D450ADC3AE90DFB048A`；ZIP 59,100,035 bytes，SHA-256 `590318392586B1657BD844D1924AEADB4C32DF741DDA8BAD27F845E362E09CBB`。

## 发布状态

- 2026-12-09T17:20:05Z（北京时间 2026-12-10 01:20:05）以 content-only 模式更新原条目，`-KeepDescription`，未传 `-NotesFile`；Steam 返回 `k_EResultOK`，耗时 9.03 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 60,710,475 bytes，与本地包一致；`time_updated` 1796836804（2026-12-09T17:20:04Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）。
- 简介保持 1.52 时加入的韩语校对致谢（Terrinens），本次未改写；远程简介与发布前逐字一致，SHA-256 `605324CAD7397888DF1966A5BDDC9304CFE82FCE501F91AEFCE78F7DC0E4B098`。
- 证据：`dist/workshop-1.58/`（`release-files.json`、`package.json`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-before.json`、`remote-after.json`、`runtime-cg-night.log`、`runtime-mother-portraits.log`、`runtime-cg-chapter.log`、`runtime-release-qa.log`、`project-check.log`）、`dist/EleanorRomance-1.58.zip`。
- 文档：重新生成 `docs/CURRENT_TEXT_READING.md`（v1.58），保留 `docs/CURRENT_TEXT_READING_1.57.md` 快照。
- GitHub：本次同步 1.58 源码、贴图、四语言、测试与发布记录。Nexus 1.58 未打包或上传。
