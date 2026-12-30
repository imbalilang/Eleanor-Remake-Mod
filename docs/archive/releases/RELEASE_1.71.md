# 1.71 发布记录（2026-12-30）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

- 侍从线文案连续性修订（`Content/maid_v2.json` 7 处，英文 `en` 字段同步）：移除与 1.69 重构后分支冲突的“账本旧货整修栏”回指，开销改为记在随身的纸条/开销单上；台灯“买回去”→“来看过”、夸店“东西便宜”→“货实在”、母亲“等我母亲出来”→“以后母亲也能安生住下”，不再预设母亲仍被关押或台灯已被买走。
- 革命军线 `v2_r4c3` 选项 1 改为“直接揣走，店里风声我兜着。”（`label_en` 同步）。
- 恢复恋爱线结局后日常《上层旧识》（`love_daily_1`，19 行，中英源文齐备）：结局后共 12 场（恋爱/侍从/革命军各 4 场，后宫日常不变）。
- 四语言同步：对 31 条受影响 key 定向翻译（19 条新 key + 8 条改动 key；4 条启发式假阳性保留原译），ZH/EN/JA/KO 各 4,166 键，键集一致。
- 工具与文档：`tools/check_project.py` 新增连续性反回归检查（ST-01/02/03 及暗号、绷带正例）与 `docs/story_state_facts.json` 跨章账本校验（导入 `skills/game-dialogue-pipeline/scripts/story_state_facts.py`）；`tools/cg_writer/run_decoupled.py` 标记为 `[DEPRECATED legacy adapter]` 并限制为 2 次抽稿；`tools/render_current_reading.py` 更新结局后日常说明；新增 2026-12-30 管线文档三份、`docs/story_state_facts.json` 与 `skills/game-dialogue-pipeline/`；更新 `docs/INDEX.md`、`docs/PROJECT_HISTORY.md`、`docs/archive/README.md`。
- 保留 1.70 革命军线重构及全部更早内容。

不包含：Nexus 1.71 包、本地 `Mods/` 部署、路线图维护；未修改 Workshop 标题或简介。

## 验证

- Release 编译（`dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `python tools/check_project.py`：通过；四语各 4,166 键，键集一致。
- `tools/test_cg_album.ps1`：PASS。
- `tools/test_cg_chapter_flows.ps1`：PASS。
- `tools/test_cg_night_flows.ps1`：PASS。
- `tools/test_runtime_flows.ps1 -ReleaseQA`：PASS。
- `tools/test_runtime_flows.ps1 -Maid -Dual -Rewrite`：PASS。
- `python tools/test_cg_gate.py`（24 项）、`python tools/test_cg_blind.py`（10 项）：通过。
- `tools/scan_package.ps1`（对 `dist/workshop-1.71/EleanorRomance` 与游戏 Managed）：通过（扫描 2,053 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`、`deprecatedCapabilities=[]`）。
- Workshop 包：236 文件，83,143,570 bytes；DLL SHA-256 `37B8D9C7AA8C74B3341266BE1A597F89E79A7FA5DE4A0E999859ACE62C6D7231`；ZIP 81,321,114 bytes，SHA-256 `E4E9BD7A5381B662953D3A0DD850759B07E263A5F36843863F63F4FF534D3534`；更新说明 SHA-256 `DBC53A90EC94A945FC3BEF7EC709459DD9B828909335863ACB05A4E47DC45F23`。

## 发布状态

- 2026-12-30T10:57:29Z（北京时间 2026-12-30 18:57:29）以 content-only 模式更新原条目，`-KeepDescription`，并通过 `-NotesFile docs/WORKSHOP_CHANGELOG_1.71.txt` 提交 1.71 更新说明；Steam 返回 `k_EResultOK`，耗时 7.06 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 83,143,570 bytes，与本地包一致；`time_updated` 1798628248（2026-12-30T10:57:28Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）、所有者 `76561198109201343`；简介与发布前一致，未改动。
- 标题与简介本次未修改。
- 证据：`dist/workshop-1.71/`（`release-files.json`、`package.log`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-before.json`、`remote-after.json`）、`dist/EleanorRomance-1.71.zip`，以及 `dist/test_*_171.log` 测试日志。
- GitHub：本次同步 1.71 源码、正文、四语言、测试与文档到 `main`。Nexus 1.71 未打包或上传。
