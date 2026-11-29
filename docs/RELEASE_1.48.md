# 1.48 发布记录（2026-11-29）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

本次基于 1.47 重做假叔叔箱子流程、对齐原游戏 NPC 名称并补上数据盘结算，升版本号至 1.48：

- 第 4 章叔叔的箱子改为在开场对白最后一句（“他把盒子往柜台里推了推”）才放上柜台；柜台没有空间时提示 `er_uncle_counter_space`，选项与警报暂不开放，移走柜台物品后通过 `onItemRemovedToCounters` 自动重试。原实现在第 3 句就触发，盒子会提前出现。
- 收下或从柜台买下后箱子才归玩家所有（`GeneralHelper.SetItemOwned`）并移除 `free` 标记；拒绝则收回并销毁。举报走 `tryInterceptReport`：先把箱子摆上柜台、按 100 价值 `InitStolenItem` 登记为赃物，再返回 `false` 让原生举报/逮捕/记录流程继续。
- 新增 `RomanceState.UncleCratePriceFixed`：旧存档中已收下但仍带 `free` 标记的箱子在 `OnGameLoadedLate` 自动修复一次（原生 `LoadGame` 已先解码库存，`EmporiumEntry` 可用）。
- 该 NPC 的显示名改用原游戏 ClientName：简中“埃莉诺的叔叔”、英文“Eleanor's Uncle”、日文“エレノアのおじ”、韩文“엘레노어의 삼촌”（游戏韩文表为空，按原名意译）。同步 `ui_text_zh/en.json`、`ja_translations.json`、`ja_batch_ui_remaining.py`、`ko.csv`、举报测试与正文阅读渲染器。
- 新增 `RomanceState.DriveBountyPaid` / `LeakNewsQueued` 与 `StoryEngine.SettleDriveOutcome()`：交盘换人只补发一次 300 信用点（原生 `mech_notify_eleanor_drive_bounty`）；公开/泄露只排队一次原生 `CreateEleanorLeakNews`。读档、推进选择与商店每日入口均会结算并去重。
- 陷阱监听改为第 6/7 章原生来访或已收下赃物时触发，成功后清 `CrateKept`，事件记录走原生 `RecordArrest`。
- 重新生成四语言本地化（3,161 键，含新增 `er_uncle_counter_space`）、`docs/CURRENT_TEXT_READING.md`（v1.48）与 `README.md` 1.48 日志。
- 不改路线、选项结果、目标日、排期或结局；保留 1.47/1.46/1.45 及更早全部内容与修复。

不包含：Nexus 发布包、本地 `Mods/` 部署、路线图改动；未修改 Workshop 简介、标题或更新说明。

## 验证

- Release 编译（`dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `tools/test_runtime_flows.ps1 -ReleaseQA -Managed 'B:\Probably Stolen_Data\Managed'`：全部 PASS（117 条选择路径、468 次回放；含举报取证、四路线排期与约会流程）。
- `tools/test_cg_night_flows.ps1`：全部 PASS（13 场夜间 CG、边界、跨 MOD 睡眠拦截）。
- `python tools/check_project.py`：通过；四语言各 3,161 键，键集一致。
- `tools/scan_package.ps1`（PowerShell 7，对 `dist/workshop-1.48/EleanorRomance` 与游戏 Managed）：通过（扫描 1,827 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`）。
- Workshop 包：280 文件，65,488,694 bytes；DLL SHA-256 `488522B2B43E26E82CFABB537DFD272013825FB97FD7C0DF9639C153E59570DE`；ZIP 64,098,333 bytes，SHA-256 `A7443E04886BB2567D20C67B7A2A0DDA103BA296C0EF481C7CA32A96CADC4A5F`。

## 发布状态

- 2026-11-29T06:59:35Z（北京时间 2026-11-29 14:59:35）以 content-only 模式更新原条目，`-KeepDescription`，未传 `-NotesFile`；Steam 返回 `k_EResultOK`，耗时 5.03 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 65,488,694 bytes，与本地包一致；`time_updated` 1795935575（2026-11-29T06:59:35Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）；简介 SHA-256 仍为 `88FFA20908973A0AE7BF9CFB3BC5D17D1658E27B54168C41C462FF4550C6A27C`，标题与简介未被修改。
- 证据：`dist/workshop-1.48/`（`release-files.json`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-after.json`）、`dist/EleanorRomance-1.48.zip`。
- GitHub：本次同步 1.45–1.48 的仓库内容。Nexus 未发布。
