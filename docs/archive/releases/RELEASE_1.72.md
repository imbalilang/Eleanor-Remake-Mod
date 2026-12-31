# 1.72 发布记录（2026-12-31）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

- 重写 13 场多镜 CG 章节（`Content/CG章节/E*.md` 对应夜戏）：窗口前场、图上题字与 CG 后对白按多模态 QA 与播放连续性重写；`love_night_book`（《看书害羞》）改为双图演出，新增 `er_event_love_book_cg_2.png`（《合书留人》），相册恋爱线 16 格、全路线 62 格。
- 修订其余独立 CG 章节：`maid_stage_soundcheck` 补入 CG 后对白，`rev_ride` 补入收车后的 CG 后短场，`maid_trade_shopkeeper`、`maid_trade_shutters`、`love_trade_wall`、`love_trade_kiss`、`love_day_promenade`、`dual_trade_dice`、`dual_trade_brooch`、`rev_trade_sill` 同步重写窗口与 CG 后文案。
- 路线与结局后日常润色：`love_a3_04`、`dr_daily_1`、`dv01`、`dv04`、`dv08`、`dv13`、`v2_r1c1`、`v2_r2c2`、`c10`、`c12`、`v2_a1c2`、`v2_apron_prep`、`rev_daily_2` 对白与表情修订；补回 `dv01_b004`、`dv01_shop`、`dr_daily_1_open` 三处 SEC 同伴表情标签，`dv13_b004` 扩充并重配表情。
- 四语言同步：CG 章节、路线改动与新键全部补齐英/日/韩翻译（CG 章节 EN 490 条，v06 EN 28 条，结局后日常 EN 1 条，JA/KO 各 674 条），ZH/EN/JA/KO 各 4,194 键，键集一致。
- 工具与测试：同步 `docs/story_state_facts.json` 与 `skills/game-dialogue-pipeline`（v8.2.3 更新、新增 4 份提示词与 2026-12-31 维护者交接清单）；`tools/cg_writer/run_decoupled.py --send` 正式退役；`test_cg_night_flows.ps1`（soundcheck、rev_ride 的 CG 舞台断言）与 `test_release_qa.ps1`（`dv13_b004` 同伴行编号）按新章节结构更新。
- 保留 1.71 修订及全部更早内容（含本地提交 `5d67727` 的多镜 CG 重写与《看书害羞》CG2）。

不包含：Nexus 1.72 包、本地 `Mods/` 部署、路线图维护；未修改 Workshop 标题或简介。

## 验证

- Release 编译（`dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `python tools/check_project.py`：通过；四语各 4,194 键，键集一致，无中文残留英文/韩文。
- `tools/test_cg_album.ps1`：PASS（4 路线 16/16/15/15 = 62 格）。
- `tools/test_cg_chapter_flows.ps1`：PASS。
- `tools/test_cg_night_flows.ps1`：PASS（46 项）。
- `tools/test_runtime_flows.ps1 -ReleaseQA`：PASS（39 项）。
- `tools/test_runtime_flows.ps1 -Maid -Dual -Rewrite`：PASS。
- `python tools/test_cg_gate.py`（49 项）、`python tools/test_cg_blind.py`（10 项）：通过。
- `tools/scan_package.ps1`（对 `dist/workshop-1.72/EleanorRomance` 与游戏 Managed）：通过（扫描 2,053 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`、`deprecatedCapabilities=[]`）。
- Workshop 包：237 文件，83,794,144 bytes；DLL SHA-256 `D46ABDDA54C570E5CC4C2A8C63EC34EDEEC6B2A082305FCBB68E35D0F4720C65`；ZIP 81,980,127 bytes，SHA-256 `A090FE1DCA21F1712FC496F704B6A159861922320739B5C64834FFD184BF5FEA`；更新说明 SHA-256 `4167C5C601D8C66027BF5390500D2C514A71466F07E75DB055192969EE7A6A98`。

## 发布状态

- 2026-12-31T11:19:44Z（北京时间 2026-12-31 19:19:44）以 content-only 模式更新原条目，`-KeepDescription`，并通过 `-NotesFile docs/WORKSHOP_CHANGELOG_1.72.txt` 提交 1.72 更新说明；Steam 返回 `k_EResultOK`，耗时 8.09 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 83,794,144 bytes，与本地包一致；`time_updated` 1798715983（2026-12-31T11:19:43Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）、所有者 `76561198109201343`；简介与发布前一致，未改动。
- 标题与简介本次未修改。
- 证据：`dist/workshop-1.72/`（`release-files.json`、`package.log`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-before.json`、`remote-after.json`）、`dist/EleanorRomance-1.72.zip`，以及 `dist/test_*_172.log` 测试日志。
- GitHub：本次同步 1.72 源码、正文、四语言、测试与文档到 `main`（含此前未推送的 `5d67727`）。Nexus 1.72 未打包或上传。
