# 1.70 发布记录（2026-12-29）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

- 革命军线 11 章去树洞化与原版对齐重构：店主以看货、验枪、算账、担险和暗号参与，不再只是被动倾听；重写 `v2_r2c1`、`v2_r2c2`、`v2_r4c1`、`v2_r4c2`、`v2_r4c3`、`v2_r4c4` 等章节，微调 `v2_r1c1`、`v2_r1c2`、`v2_r2c3`、`v2_r3c1`、`v2_r3c2`。
- 革命军线道具与暗号对齐《深空当铺》原版设定（防弹衬垫、弹簧、地下消炎药、止血绷带、软膏与药膏绷带、能量棒、巧克力糖纸，以及“花园年久失修 / 换地方度假”暗号）；保留克制、不捅破名分的基调与原有 CG/夜戏。
- 其他路线与 CG：修订 E1/E3 等 CG 章节、后宫线与侍从线对白和画面衔接；结局后日常中恋爱线精简为 3 场，侍从/革命军各 4 场，后宫日常不变。
- 表情与工具：`eleanor2` 的 `tsun` 表情映射到 `serious`；`tools/render_current_reading.py` 同步恋爱结局后日常 3 场说明。
- 四语言文本同步，键集 4,147；新增革命军线重构规划文档，更新 `docs/INDEX.md`、`docs/PROJECT_HISTORY.md`、`docs/archive/README.md`。
- 保留 1.69 侍从线重构及全部更早内容。

不包含：Nexus 1.70 包、本地 `Mods/` 部署；未修改 Workshop 标题或简介。

## 验证

- Release 编译（`dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `python tools/check_project.py`：通过；四语各 4,147 键，键集一致。
- `tools/test_cg_album.ps1`：PASS。
- `tools/test_cg_chapter_flows.ps1`：PASS。
- `tools/test_cg_night_flows.ps1`：PASS。
- `tools/test_runtime_flows.ps1 -ReleaseQA`：PASS。
- `tools/test_runtime_flows.ps1 -Maid -Dual -Rewrite`：PASS。
- `python tools/test_cg_gate.py`、`python tools/test_cg_blind.py`：通过。
- `tools/scan_package.ps1`（对 `dist/workshop-1.70/EleanorRomance` 与游戏 Managed）：通过（扫描 2,053 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`、`deprecatedCapabilities=[]`）。
- Workshop 包：236 文件，83,133,870 bytes；DLL SHA-256 `03D1A09A7789DE78195506FBCB1A31BAC13594E1D2E7EB740901765611B2894F`；ZIP 81,318,268 bytes，SHA-256 `54BDF10E969CB6DE3ACBE719C529661BF3ADA0A295248581BF4BCC712249C26C`；更新说明 SHA-256 `2FD2848B7FA4E38CD74F9C546F115C9C433D7C89E641055CC814FDD97705A319`。

## 发布状态

- 2026-12-29T11:19:26Z（北京时间 2026-12-29 19:19:26）以 content-only 模式更新原条目，`-KeepDescription`，并通过 `-NotesFile docs/WORKSHOP_CHANGELOG_1.70.txt` 提交 1.70 更新说明；Steam 返回 `k_EResultOK`，耗时 6.17 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 83,133,870 bytes，与本地包一致；`time_updated` 1798543164（2026-12-29T11:19:24Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）、所有者 `76561198109201343`。
- 标题与简介本次未修改。
- 证据：`dist/workshop-1.70/`（`release-files.json`、`package.log`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-before.json`、`remote-after.json`）、`dist/EleanorRomance-1.70.zip`，以及 `dist/test_*_170.log` 测试日志。
- GitHub：本次同步 1.70 源码、正文、四语言、测试与文档到 `main`。Nexus 1.70 未打包或上传。
