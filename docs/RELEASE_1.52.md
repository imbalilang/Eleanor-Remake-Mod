# 1.52 发布记录（2026-11-30）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

本次基于 1.51 更新表情面部校准与耳饰一致性，升版本号至 1.52：

- 更新 50 组表情的高清/常规两档贴图（共 100 张）：埃莉诺前期/后期常服、拾荒装、晚会礼服、女仆装、革命军正装、战术背心，莉迪亚日常/约会，索菲娅日常/居家。
- 按批准的面部参考重新对位眉形、眼睑与眼神、虹膜、嘴线、腮红，以及受影响表情的耳饰像素；高清与常规从同一面部修订导出，站位与透明轮廓保持与底图一致。
- 全部 94 对表情复核通过；高清差分重新导出为 21 张完整底图 + 94 张无损差分（115 个文件）。
- 不改剧情、代码、路线、选项、目标日、排期或结局；保留 1.51/1.50 及更早全部内容与修复。路线图保持 1.51，本轮没有路线变化。

不包含：Nexus 1.52 包、本地 `Mods/` 部署；未修改 Workshop 标题或简介。

## 验证

- 资产：100 个改动文件严格成对（50 个 key × 高清/常规），全部存在于 `PortraitsHD/index.csv`；`全部表情验收.json` 记录 94/94 通过、本轮更新 50 对；`pack_hd_portraits.py` 重新导出 21 张完整底图 + 94 张无损差分，共 115 个文件。
- Release 编译（`dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `tools/test_runtime_flows.ps1 -Managed 'B:\Probably Stolen_Data\Managed' -ReleaseQA`：全部 PASS。
- `tools/test_cg_night_flows.ps1`：全部 PASS。
- `tools/test_mother_portraits.ps1 -Managed 'B:\Probably Stolen_Data\Managed'`：PASS。
- `python tools/check_project.py`：通过；四语言各 3,161 键，键集一致。
- `tools/scan_package.ps1`（PowerShell 7，对 `dist/workshop-1.52/EleanorRomance` 与游戏 Managed）：通过（扫描 1,830 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`）。
- Workshop 包：280 文件，65,962,479 bytes；DLL SHA-256 `27B35D97E51721A6C2F7F6423B36FDE73DEA0AD06A94AEC296464C1C009FECD6`；ZIP 64,562,216 bytes，SHA-256 `1BACE2499AF6677A3EFE957B56506DE243FD3A8DF2B53DE7F6AAA962403C1E5D`。

## 发布状态

- 2026-11-30T11:18:17Z（北京时间 2026-11-30 19:18:17）以 content-only 模式更新原条目，`-KeepDescription`，未传 `-NotesFile`；Steam 返回 `k_EResultOK`，耗时 17.54 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 65,962,479 bytes，与本地包一致；`time_updated` 1796037497（2026-11-30T11:18:17Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）。
- 简介保持发布前的最新版本：作者已在工坊简介末尾加入韩语校对致谢（Terrinens），本次 `-KeepDescription` 原样保留，未写入 manifest 描述。
- 证据：`dist/workshop-1.52/`（`release-files.json`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-after.json`）、`dist/EleanorRomance-1.52.zip`。
- GitHub：本次同步 1.52 的表情贴图与版本记录。Nexus 1.52 未打包或上传。
