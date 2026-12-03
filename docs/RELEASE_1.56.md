# 1.56 发布记录（2026-12-03）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

- MOD 配置的 `portrait_quality` 项改为「画像类型」，三个选项为：
  - `Auto`：沿用原判定，跟随《少女当铺》高清包（工坊 3842430578）；启用时使用高清晰度，否则使用低清晰度。
  - `低清晰度`
  - `高清晰度`
- 选项说明中新增提示：高清晰度可能在部分分辨率下表现异常，可以手动切换到低清晰度。该提示已同步简中/英/日/韩四语言。
- 同步更新 76 组表情的高清/常规两档贴图，共 150 张（高清 76 张、常规 74 张），调整视线、眼睑与嘴线等表情细节；图片尺寸与格式校验通过。
- 本地化键数增至 3,693，四语言键集一致。
- 不改剧情文本、路线、选项、目标日、排期或结局；保留 1.55 王尔德流程与 CG 多语言、1.54 闭店 CG 入店、1.53 表情校准、1.52 韩语校对及更早内容与修复。

不包含：Nexus 1.56 包、本地 `Mods/` 部署；未修改 Workshop 标题或简介。

## 验证

- Release 编译（本地 .NET SDK 8.0.404 运行 `dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `tools/test_runtime_flows.ps1 -Managed 'B:\Probably Stolen_Data\Managed' -ReleaseQA`：全部 PASS。
- `python tools/check_project.py`：通过；简中/英各 3,693 键，四语言键集一致。
- 表情贴图：76 张高清均为 1470×1070 RGBA，74 张常规均为 288×212 RGBA。
- `tools/scan_package.ps1`（PowerShell 7，对 `dist/workshop-1.56/EleanorRomance` 与游戏 Managed）：通过（扫描 1,879 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`、`deprecatedCapabilities=[]`）。
- Workshop 包：280 文件，68,391,974 bytes；DLL SHA-256 `C7F823A51F83B7321F50653A25C1A9C3B3D866A61AB565BAD94D039EA82B1C8D`；ZIP 66,790,989 bytes，SHA-256 `EEDA2E21C9D7822205C1AC4A0C1A3FDD1B7656180979E3497A3BC65C717F1CC5`。

## 发布状态

- 2026-12-03T01:41:27Z（北京时间 2026-12-03 09:41:27）以 content-only 模式更新原条目，`-KeepDescription`，未传 `-NotesFile`；Steam 返回 `k_EResultOK`，耗时 9.03 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 68,391,974 bytes，与本地包一致；`time_updated` 1796262087（2026-12-03T01:41:27Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）。
- 简介保持 1.52 时加入的韩语校对致谢（Terrinens），本次未改写；远程简介与发布前逐字一致，SHA-256 `605324CAD7397888DF1966A5BDDC9304CFE82FCE501F91AEFCE78F7DC0E4B098`。
- 证据：`dist/workshop-1.56/`（`release-files.json`、`package.json`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-before.json`、`remote-after.json`、`runtime-release-qa.log`、`project-check.log`）、`dist/EleanorRomance-1.56.zip`。
- GitHub：本次同步 1.56 源码、贴图、四语言与发布记录。Nexus 1.56 未打包或上传。
