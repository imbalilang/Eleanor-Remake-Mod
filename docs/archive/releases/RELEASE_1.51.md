# 1.51 发布记录（2026-11-30）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

本次基于 1.50 调整独立旁白横幅位置并同步路线图，升版本号至 1.51：

- `src/NarrationBox.cs`：旁白横幅不再固定在营业窗口顶部，改为按客户端与玩家对话框的实际位置取中点；只有一侧气泡可见时贴近该侧；左右/上下边距和对话区域限制保留，缩放、刷新、特写/常规模式切换时重新布局。
- `docs/route_map.html`：`DATA.version` / `updated` 更新为 1.51 / 2026-11-30，`commonTextRevision` 同步；玩家文案中的旧 NPC 称呼改为“那个自称叔叔的男人／箱子事件”。路线、选项结果、目标日、入线条件、五个结局与 E5–E8 别名不变。
- `docs/ROUTE_MAP_MAINTENANCE.md`：补充 1.51 维护记录；当前版本为 5 个攻略（共同 + 四条主线）、20 幕、5 个现行结局。
- 1.50 的《少女当铺》基础包/高清包兼容、`eleanor2/3` 表情基准、1.49 的 CG/夜间窗口立绘槽位和革命军皮衣场景文本全部保留。
- 不改剧情、路线、选项结果、目标日、排期或结局。

不包含：Nexus 1.50/1.51 包、本地 `Mods/` 部署；未修改 Workshop 简介、标题或更新说明。

## 验证

- Release 编译（`dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `tools/test_runtime_flows.ps1 -Managed 'B:\Probably Stolen_Data\Managed' -ReleaseQA`：全部 PASS。
- `tools/test_cg_night_flows.ps1`：全部 PASS。
- `tools/test_mother_portraits.ps1 -Managed 'B:\Probably Stolen_Data\Managed'`：PASS。
- `python tools/check_project.py`：通过；四语言各 3,161 键，键集一致。
- `python tools/check_route_map.py`：通过（路线图 1.51 = manifest 1.51；5 个攻略、20 幕、5 个结局，场景覆盖与链接一致）。
- `tools/scan_package.ps1`（PowerShell 7，对 `dist/workshop-1.51/EleanorRomance` 与游戏 Managed）：通过（扫描 1,830 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`）。
- Workshop 包：280 文件，65,603,664 bytes；DLL SHA-256 `6B0A0463B3F60B6B43756C9B601FF38B7F00BBFB8D40011C0D3C02CEAF120D35`；ZIP 64,203,959 bytes，SHA-256 `0765A3BA2574D15818B0F57CC95AD8CE8E7461A5FA87F6D75A4622D26858574F`。

## 发布状态

- 2026-11-30T04:25:10Z（北京时间 2026-11-30 12:25:10）以 content-only 模式更新原条目，`-KeepDescription`，未传 `-NotesFile`；Steam 返回 `k_EResultOK`，耗时 11.54 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 65,603,664 bytes，与本地包一致；`time_updated` 1796012711（2026-11-30T04:25:10Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）；简介 SHA-256 仍为 `88FFA20908973A0AE7BF9CFB3BC5D17D1658E27B54168C41C462FF4550C6A27C`，标题与简介未被修改。
- 证据：`dist/workshop-1.51/`（`release-files.json`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-after.json`）、`dist/EleanorRomance-1.51.zip`。
- GitHub：本次同步 1.51 的仓库内容。Nexus 1.50/1.51 未打包或上传。
