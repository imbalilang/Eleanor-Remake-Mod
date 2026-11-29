# 1.45 发布记录（2026-11-29）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

本次基于 1.44 修复晨间 CG 触发与婚礼立绘，并更新一批结局/事件 CG，升版本号至 1.45：

- 修复恋爱线第 5 天晨间回床 CG：`ChapterVisits.Morning()` 现在要求已接受表白（`LoveState.A3T2Done`）且前一晚确有留宿记录才播放；条件不满足时清除 `wake` 标记、写日志并直接放行，不再排入无来源的晨间图，也不再锁住开门、侧门、睡袋与夜游地图。
- 婚礼开场（`LoveStory.CreateAct3Wedding`）不再额外隐藏埃莉诺立绘：删除 `StoryPresentation.HideHostPortrait()` 及其恢复字段，索菲娅以同伴立绘形式同框，埃莉诺保持可见。
- 更新 11 张运行贴图：E1 婚礼、E3 侍从结局、E4 后宫店内、E9 革命军敲门结局，以及后宫骰子/点头/对手、恋爱书、侍从 gala、革命军窗台/手腕事件 CG；统一耳饰、修整面部与制服对齐，并修正手部等细节（含《对手》拇指修整）。
- 更新 `tools/test_cg_night_flows.ps1`（新增第 5 天晨间 CG 放行/跳过回归）与 `tools/test_mother_portraits.ps1`（新增婚礼开场不隐藏埃莉诺的 IL 校验）。
- `manifest.xml`、`README.md`、`docs/NEXUS_README.txt` 版本同步至 1.45，重新生成 `docs/CURRENT_TEXT_READING.md`（v1.45）。
- 不改路线、选项结果、目标日、排期或结局；本地化键集保持 3,158 不变；保留 1.44 及更早全部内容与修复。

不包含：Nexus 发布包、本地 `Mods/` 部署、路线图改动、GitHub 推送；未修改 Workshop 简介、标题或更新说明。

## 验证

- Release 编译（`dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `tools/test_cg_night_flows.ps1`：全部 PASS，含新增“fresh day 5 与晨间自动存档”和“未达成晨间 CG 跳过并释放卷帘门/侧门/睡袋/地图”用例。
- `tools/test_mother_portraits.ps1 -Managed 'B:\Probably Stolen_Data\Managed'`：PASS（含婚礼开场保留埃莉诺立绘、保留索菲娅同伴立绘的 IL 校验）。
- `tools/test_cg_chapter_flows.ps1 -Managed 'B:\Probably Stolen_Data\Managed'`：PASS。
- `python tools/check_project.py`：通过（zh/en 各 3,158 键零缺失，`manifest.xml` 字符集校验通过）。
- `tools/scan_package.ps1`（PowerShell 7，对 `dist/workshop-1.45/EleanorRomance` 与游戏 Managed）：通过（扫描 1,786 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`）。
- Workshop 包：164 文件，33,144,869 bytes；DLL SHA-256 `C121EA48465D2FB4D6E8066CEF7F8BCF2A83917DEEC87B79A8FE0FB3D288B305`；ZIP SHA-256 `1FF97840FC348FE8A0C1D33DB28629F99C91A533BF07F7843E29606D79092EC2`。

## 发布状态

- 2026-11-28T16:56:18Z（北京时间 2026-11-29 00:56:18）以 content-only 模式更新原条目，`-KeepDescription`，未传 `-NotesFile`；Steam 返回 `k_EResultOK`，耗时 7.03 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 33,144,869 bytes，与本地包一致；`time_updated` 1795884978（2026-11-28T16:56:18Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）；简介 SHA-256 仍为 `88FFA20908973A0AE7BF9CFB3BC5D17D1658E27B54168C41C462FF4550C6A27C`，标题与简介未被修改。
- 证据：`dist/workshop-1.45/`（`release-files.json`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-after.json`）、`dist/EleanorRomance-1.45.zip`。
- Nexus 未发布；GitHub 未推送。
