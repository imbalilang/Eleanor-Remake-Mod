# 1.53 发布记录（2026-11-30）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

本次基于 1.52 韩语校对版更新表情面部校准与耳饰一致性，版本号修正为 1.53：

- 更新 50 组表情的高清/常规两档贴图（共 100 张）：埃莉诺前期/后期常服、拾荒装、晚会礼服、女仆装、革命军正装、战术背心，莉迪亚日常/约会，索菲娅日常/居家。
- 按批准的面部参考重新对位眉形、眼睑与眼神、虹膜、嘴线、腮红，以及受影响表情的耳饰像素；高清与常规从同一面部修订导出，站位与透明轮廓保持与底图一致。
- 全部 94 对表情复核通过；高清差分重新导出为 21 张完整底图 + 94 张无损差分（115 个文件）。
- 包含 1.52 的韩语本地化校对（GitHub `09c1ff4`，Terrinens；键集 3,161）。
- 不改剧情、代码、路线、选项、目标日、排期或结局；路线图保持 1.51，本轮没有路线变化。

不包含：Nexus 1.53 包、本地 `Mods/` 部署；未修改 Workshop 标题或简介。

## 验证

- 资产：100 个改动文件严格成对（50 个 key × 高清/常规），全部存在于 `PortraitsHD/index.csv`；`全部表情验收.json` 记录 94/94 通过、本轮更新 50 对；`pack_hd_portraits.py` 重新导出 21 张完整底图 + 94 张无损差分，共 115 个文件。
- Release 编译（`dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `tools/test_runtime_flows.ps1 -Managed 'B:\Probably Stolen_Data\Managed' -ReleaseQA`：全部 PASS。
- `tools/test_cg_night_flows.ps1`：全部 PASS。
- `tools/test_mother_portraits.ps1 -Managed 'B:\Probably Stolen_Data\Managed'`：PASS。
- `python tools/check_project.py`：通过；四语言各 3,161 键，键集一致。
- `tools/scan_package.ps1`（PowerShell 7，对 `dist/workshop-1.53/EleanorRomance` 与游戏 Managed）：通过（扫描 1,830 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`）。
- Workshop 包：280 文件，65,962,865 bytes；DLL SHA-256 `1CCE4838C070BE76C23FF27EC339424D0C15C81B9FF9916484E2C664B6649CD3`；ZIP 64,562,441 bytes，SHA-256 `1548141E3B83E89A62A273B0E4AB3975B989ADA2B4270AE6DED5D65DFC32EF68`。

## 发布状态

- 2026-11-30T11:39:11Z（北京时间 2026-11-30 19:39:11）以 content-only 模式更新原条目，`-KeepDescription`，未传 `-NotesFile`；Steam 返回 `k_EResultOK`，耗时 13.04 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 65,962,865 bytes，与本地包一致；`time_updated` 1796038751（2026-11-30T11:39:11Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）。
- 简介保留 1.52 时加入的韩语校对致谢（Terrinens），本次未改写；简介 SHA-256 `605324CAD7397888DF1966A5BDDC9304CFE82FCE501F91AEFCE78F7DC0E4B098`。
- 证据：`dist/workshop-1.53/`（`release-files.json`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-after.json`）、`dist/EleanorRomance-1.53.zip`。
- GitHub：本次同步 1.52 韩语记录与 1.53 表情记录及版本号修正。Nexus 1.53 未打包或上传。
