# 1.59 发布记录（2026-12-11）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

- 全线路文本整修：公共线、恋爱线、后宫线、侍从线、革命军线、CG 章节与结局后日常统一空间站世界观与术语，包括小行星带/外环矿区、配给与供水、上层演艺中心、通行卡、监管、老板/店主、金属廊道与货运隧道等。
- 后宫线选择说明明确标注“进入后宫线 / 保留恋爱线”；结局后补入埃莉诺与伯母恢复上层住籍和通行卡的收尾。
- 恋爱线补充案件复核盖章回执的后续台词；革命军线重写埃莉诺入队与出任务经过，补足帕斯泰尔压案、治安部封街搜人和她投身革命军的动机。
- 母亲无罪回执在满足 Route 2 保护条件的恋爱/后宫/侍从结局节点及侍从 A4C2 提交；`UncleWarned`（私下警告叔叔）纳入告白条件。
- 第 9 章回礼修复：电子元件在做出选择前显示在柜台正中；收下/付二十直接把同一件物品转为玩家持有，拒绝则收回；中途存档或读档不会重复生成。
- 侍从线营养果研究节点正确释放种子；`DriveState=4` 的旧存档在推进或读档时自动补发。
- 四语言文本与 UI 术语同步更新，键集 3,701；不改路线、目标日、排期或结局判定。
- 文档：恢复 0.67–1.34 的本地 `WORKSHOP_CHANGELOG_*` 源文件（10 份在 `docs/`，59 份在 `docs/archive/workshop/`）；新增 `docs/WORKSHOP_CHANGELOG_1.59.txt`；重建 `docs/CURRENT_TEXT_READING.md`（v1.59）。

不包含：Nexus 1.59 包、本地 `Mods/` 部署；未修改 Workshop 标题或简介。

## 验证

- Release 编译（`dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `python tools/check_project.py`：通过；四语言各 3,701 键，键集一致。
- `tools/test_runtime_flows.ps1 -ReleaseQA`：全部 PASS，覆盖四路线、文本、商店、结局回执与回礼流程。
- `tools/test_cg_chapter_flows.ps1`：PASS。
- `tools/test_cg_night_flows.ps1`：PASS。
- `tools/test_mother_portraits.ps1`：PASS。
- `tools/scan_package.ps1`（对 `dist/workshop-1.59/EleanorRomance` 与游戏 Managed）：通过（扫描 1,885 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`、`deprecatedCapabilities=[]`）。
- Workshop 包：195 文件，60,711,550 bytes；DLL SHA-256 `89D9C5220593E0046CA8B9FC48B7EECD8C8B16EB4A86806B2F46618741344331`；ZIP 59,103,090 bytes，SHA-256 `5D36DC9C687A103648371B9509CD0911793689525062BC23333D93C3CE67EF70`。

## 发布状态

- 2026-12-11T11:02:04Z（北京时间 2026-12-11 19:02:04）以 content-only 模式更新原条目，使用 `-KeepDescription` 并通过 `-NotesFile docs/WORKSHOP_CHANGELOG_1.59.txt` 提交 1.59 更新说明；Steam 返回 `k_EResultOK`，耗时 7.08 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 60,711,550 bytes，与本地包一致；`time_updated` 1796986923（2026-12-11T11:02:03Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）、所有者 `76561198109201343`。
- 标题与简介本次未修改；更新说明按 2026-12-11 调整后的规则由 Agent 随发布写入。
- 证据：`dist/workshop-1.59/`（`release-files.json`、`package.log`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-before.json`、`remote-after.json`、`runtime-release-qa.log`、`runtime-cg-chapter.log`、`runtime-cg-night.log`、`runtime-mother-portraits.log`）、`dist/EleanorRomance-1.59.zip`。
- GitHub：本次同步 1.59 源码、文本、四语言、测试、更新说明与本地版本日志到 `main`。Nexus 1.59 未打包或上传。
