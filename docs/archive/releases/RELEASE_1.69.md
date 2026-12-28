# 1.69 发布记录（2026-12-28）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

- 侍从线主从卖身契核心章节重构：以柜底单页“卖身契”、账本“旧货整修栏”与“用我自己的名字”为主线，重写 `v2_a0c1`、`v2_a1c3`、`v2_a2c2`、`v2_p1_settled`、`v2_a3c1`、`v2_a4c2`、`v2_a4c4` 等章节；统一四语“卖身契”称呼。
- 同步更新《用我自己的名字》CG 题字（“我，埃莉诺，我自愿成为……”）与结局后日常中的“卖身契”表述。
- 对话流程精简：共同线第 1/3 章、第 9–11 章前奏、威胁章、第 14 章，以及恋爱线、后宫 v2、革命军 v2、侍从 v2 中移除冗余选项，改为紧凑线性对白。
- CG 章节与表情：修订 E1/E3/E4/E9 多场 CG 章节的台词、亲密场景文本与画面节奏；补齐 `eleanor2`/`eleanor3` 表情映射，修正同伴对白表情刷新，侍从线换上白围裙后的经营/分红来访改用侍从装与对应表情。
- 节奏与触发修正：调整恋爱线、后宫线、革命军线与侍从线多处 CG 触发间隔和顺序，修复双路线结局后日常解锁条件等相关逻辑。
- 四语言文本同步，键集 4,109；更新 `docs/INDEX.md`、`docs/PROJECT_HISTORY.md`、`docs/archive/README.md` 及侍从线重构规划文档。
- 保留 1.68 的相册、F9 调试工具及全部更早内容。

不包含：Nexus 1.69 包、本地 `Mods/` 部署；未修改 Workshop 标题或简介。

## 验证

- Release 编译（`dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `python tools/check_project.py`：通过；四语各 4,109 键，键集一致；24 个 CG 章节 803 键检查通过。
- `tools/test_cg_album.ps1`：PASS（61 格相册顺序、逐张解锁、旧键兼容、按钮初始色调）。
- `tools/test_cg_chapter_flows.ps1`：PASS。
- `tools/test_cg_night_flows.ps1`：PASS（含 DebugPlay 24 章与 CG 舞台 Continue 检查）。
- `tools/test_runtime_flows.ps1 -ReleaseQA`：PASS。
- `tools/test_runtime_flows.ps1 -Maid -Dual -Rewrite`：PASS。
- `python tools/test_cg_gate.py`（24 项）、`python tools/test_cg_blind.py`（10 项）：通过；`test_cg_legacy_gate.py` 因本地缺少非仓库 fixture `Art/qa/contours/2022.json` 有 1 项环境性错误，与本次发布改动无关。
- `tools/scan_package.ps1`（对 `dist/workshop-1.69/EleanorRomance` 与游戏 Managed）：通过（扫描 2,053 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`、`deprecatedCapabilities=[]`）。
- Workshop 包：236 文件，83,117,766 bytes；DLL SHA-256 `FFF966A8438304073548AF1C446C70A711A15707AD5E255F5FA861A947312341`；ZIP 81,314,856 bytes，SHA-256 `10C2B4EE2855A45412EF2D1271F2DB993A5364316109908BA33B058362E1DDDF`；更新说明 `docs/WORKSHOP_CHANGELOG_1.69.txt` SHA-256 `6113475779A0A4EEA273D493DA569EC67E183B08D011B0ACCF126D5BC813341F`。

## 发布状态

- 2026-12-28T11:15:20Z（北京时间 2026-12-28 19:15:20）以 content-only 模式更新原条目，`-KeepDescription`，并通过 `-NotesFile docs/WORKSHOP_CHANGELOG_1.69.txt` 提交 1.69 更新说明；Steam 返回 `k_EResultOK`，耗时 6.08 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 83,117,766 bytes，与本地包一致；`time_updated` 1798456520（2026-12-28T11:15:20Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）、所有者 `76561198109201343`。
- 标题与简介本次未修改。
- 证据：`dist/workshop-1.69/`（`release-files.json`、`package.log`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-before.json`、`remote-after.json`）、`dist/EleanorRomance-1.69.zip`，以及 `dist/test_*_169.log` 测试日志。
- GitHub：本次同步 1.69 源码、正文、四语言、测试与文档到 `main`。Nexus 1.69 未打包或上传。
