# 1.50 发布记录（2026-11-30）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

本次基于 1.49 修复《少女当铺》基础包/高清包兼容与表情基准，升版本号至 1.50：

- 将 `cute_portraits`（《少女当铺》基础包，工坊 3829696854）和 `cute_portraits_hd`（高清包，3842430578）识别为兼容立绘来源。Auto 模式下三者可同时启用：基础包/高清包继续负责原版和通用 NPC 立绘，本 MOD 的剧情客户保持本 MOD 立绘与表情切换；只有其他第三方立绘 MOD 才沿用让位/暂停逻辑。
- 修复 `eleanor2`/`eleanor3` 没有表情基准的问题：`PortraitExpression.BaseKey` 将两者映射到 `eleanor1` 的同一套表情（同服装、同姿势），恢复第 3 章《你按东西开价》以及使用这两个底图的警告章、艰难章、数据盘章的表情切换。
- 更新 README、`docs/NEXUS_README.txt` 与四语言配置提示，删除“不要同时启用《少女当铺》”的旧说法，明确基础包/高清包可同时启用。
- 1.49 的 CG/夜间窗口立绘槽位修复、革命军皮衣场景文本与重新导出的 92 张立绘/表情贴图一并保留。
- 不改路线、选项结果、目标日、排期或结局；保留 1.49 及更早全部内容与修复。

不包含：Nexus 1.50 包（当前 Nexus 仍为 1.49）、本地 `Mods/` 部署、路线图改动；未修改 Workshop 简介、标题或更新说明。

## 验证

- Release 编译（`dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `tools/test_runtime_flows.ps1 -Managed 'B:\Probably Stolen_Data\Managed' -ReleaseQA`：全部 PASS（117 条选择路径、468 次回放，四路线排期与结局流程）。
- `tools/test_cg_night_flows.ps1`：全部 PASS。
- `tools/test_mother_portraits.ps1 -Managed 'B:\Probably Stolen_Data\Managed'`：PASS。
- `python tools/check_project.py`：通过；四语言各 3,161 键，键集一致。
- 反射校验：`eleanor2`、`eleanor3` 均解析到 `eleanor1` 表情基准。
- `tools/scan_package.ps1`（PowerShell 7，对 `dist/workshop-1.50/EleanorRomance` 与游戏 Managed）：通过（扫描 1,830 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`）。
- Workshop 包：280 文件，65,603,980 bytes；DLL SHA-256 `6F2129D4D7ED6932CD9DD1C4238F503C77A712C16CAF124A18520623FAFBE3C1`；ZIP 64,204,012 bytes，SHA-256 `4CECFF6CC3EF04B204FAAC8B0549FB50037AFEFEAFEDA3F3B863D315384C76A1`。

## 发布状态

- 2026-11-29T18:50:47Z（北京时间 2026-11-30 02:50:47）以 content-only 模式更新原条目，`-KeepDescription`，未传 `-NotesFile`；Steam 返回 `k_EResultOK`，耗时 8.54 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 65,603,980 bytes，与本地包一致；`time_updated` 1795978247（2026-11-29T18:50:47Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）；简介 SHA-256 仍为 `88FFA20908973A0AE7BF9CFB3BC5D17D1658E27B54168C41C462FF4550C6A27C`，标题与简介未被修改。
- 证据：`dist/workshop-1.50/`（`release-files.json`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-after.json`）、`dist/EleanorRomance-1.50.zip`。
- GitHub：本次同步 1.49–1.50 的仓库内容。Nexus 1.50 未打包或上传。
