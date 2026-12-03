# 1.49 发布记录（2026-11-30）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

本次基于 1.48 修正 CG/夜间窗口立绘与对话框槽位，并同步革命军皮衣场景文本，升版本号至 1.49：

- 修复 CG 章节与夜间窗口对白中主角立绘默认落在副 NPC 位、对话框却在主 NPC 位的问题：`StoryPresentation.ShowWindow()` 把主角放到 `StoreUIManager.clientGameObject`（主位），与原生主对话框对齐；有同伴时同伴使用 `secGameObject`（副位）与 SEC 气泡。表情切换、主位立绘保存/恢复和清理按对应槽位处理。
- `ChapterVisits.WindowTalk` 在无客人时改用 `ShowWindow`；同伴名传给 `DialogueFor`，莉迪亚/索菲娅/女仆装埃莉诺的台词走 SEC 气泡，与副位立绘对齐。有宿主客人时保留原 `ShowBackups`。
- 革命军线《皮衣摩托狂飙》补充她从队里夜间行动归来、没换皮衣就赴约的开场；《皮衣Play》改为收店后直接在当铺内、使用柜台后行军垫，不再外出铺床。
- 重新导出 92 张高清/常规立绘与表情贴图（逐张解码对比 1.48，像素内容完全一致，仅编码/元数据变化），并重新生成 `docs/CURRENT_TEXT_READING.md`（v1.49）。
- 不改路线、选项结果、目标日、排期或结局；保留 1.48/1.47/1.46/1.45 及更早全部内容与修复。

不包含：Nexus 上传、本地 `Mods/` 部署、路线图改动、GitHub 推送；未修改 Workshop 简介、标题或更新说明。

## 验证

- Release 编译（`dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `tools/test_cg_night_flows.ps1`：全部 PASS。
- `tools/test_cg_chapter_flows.ps1 -Managed 'B:\Probably Stolen_Data\Managed'`：PASS。
- `tools/test_mother_portraits.ps1 -Managed 'B:\Probably Stolen_Data\Managed'`：PASS。
- `tools/test_runtime_flows.ps1 -Managed 'B:\Probably Stolen_Data\Managed' -ReleaseQA`：全部 PASS（117 条选择路径、468 次回放，四路线排期与结局流程）。
- `python tools/check_project.py`：通过。
- `tools/scan_package.ps1`（PowerShell 7，对 `dist/workshop-1.49/EleanorRomance` 与游戏 Managed）：通过（扫描 1,829 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`）。
- Workshop 包：280 文件，65,550,931 bytes；DLL SHA-256 `790EA5D2642DFA9E765E3284BE3525F57EEED5411AF2415CDB9CEF3CDEDC2E94`；ZIP 64,156,145 bytes，SHA-256 `C53F6F54852A4FC98B32E06DFCA28F827F19779AAB0DD748F50769B16679042D`。
- Nexus 包（`dist/nexus-1.49/EleanorRomance`）：281 文件，67,027,278 bytes；`manifest.xml` 为 1.49 [Nexus]，`NEXUS_README.txt` 为 1.49；`PortraitsHD` 导出 115 张（21 完整 + 94 无损差分）；DLL 同一 SHA-256；ZIP 65,587,952 bytes，SHA-256 `5CB76F6516D4D8A950B8CD98083359F39854A59E4357C84D1A1301A22EA1114D`。原生扫描通过（1,829 方法、0 findings）。

## 发布状态

- 2026-11-29T16:08:24Z（北京时间 2026-11-30 00:08:24）以 content-only 模式更新原条目，`-KeepDescription`，未传 `-NotesFile`；Steam 返回 `k_EResultOK`，耗时 8.53 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 65,550,931 bytes，与本地包一致；`time_updated` 1795968504（2026-11-29T16:08:24Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）；简介 SHA-256 仍为 `88FFA20908973A0AE7BF9CFB3BC5D17D1658E27B54168C41C462FF4550C6A27C`，标题与简介未被修改。
- 证据：`dist/workshop-1.49/`（`release-files.json`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-after.json`）、`dist/EleanorRomance-1.49.zip`。
- Nexus 1.49 本地包已生成（`dist/EleanorRomance-1.49-nexus.zip`），未上传；GitHub 未推送。
