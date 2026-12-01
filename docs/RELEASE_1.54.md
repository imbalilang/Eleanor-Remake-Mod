# 1.54 发布记录（2026-12-02）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

本次将两处闭店触发的窗口立绘场景改为普通顾客入场：

- 侍从线《第一场演出》（提前开场第 36 天，对应剧情日 46–50）：玩家尝试关门时，埃莉诺不再作为立绘直接出现在窗口，而是通过原生顾客入场流程从街道一侧走入，完成对白与 CG 后离店，并继续原有关门流程。
- 恋爱线《公主抱约会》：同样改为普通顾客走入；仍保留原对白、CG 与“只有普通客人时才自动关门”的既有保护。
- 场景进行期间锁定卷帘门、店门、睡袋、地图和下一次叫客，避免中途打断；场景结束后解除锁定并只关门一次。
- 其他闭店路径经复核无需改动：索菲娅打劫后的强制关门与后宫线付费歇业日本来就是正常顾客/来访流程；睡前、清晨的窗口对白属于另一类触发。
- 不改剧情文本、选项、路线、目标日、排期或结局；保留 1.53 表情校准、1.52 韩语校对及更早全部内容与修复。

不包含：Nexus 1.54 包、本地 `Mods/` 部署；未修改 Workshop 标题或简介。

## 验证

- Release 编译（本地 .NET SDK 8.0.404 运行 `dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `tools/test_cg_night_flows.ps1`：全部 PASS；新增覆盖试音场景的普通顾客入场、场景中关门/侧门/睡袋/地图锁定、结束后单次关门。
- `tools/test_cg_chapter_flows.ps1`：全部 PASS。
- `tools/test_runtime_flows.ps1 -Managed 'B:\Probably Stolen_Data\Managed' -ReleaseQA`：全部 PASS。
- `python tools/check_project.py`：通过；四语言各 3,161 键，键集一致。
- `tools/scan_package.ps1`（PowerShell 7，对 `dist/workshop-1.54/EleanorRomance` 与游戏 Managed）：通过（扫描 1,832 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`、`deprecatedCapabilities=[]`）。
- Workshop 包：280 文件，65,964,633 bytes；DLL SHA-256 `99ECA26BA5A932ABD0D8D03FD196B68150AC80822625CEF664A7A759B2AABC53`；ZIP 64,562,961 bytes，SHA-256 `0D8200BD546B8641B43F280597F725F856A15F6D755223285C26F7B302D5C4DD`。

## 发布状态

- 2026-12-01T18:20:11Z（北京时间 2026-12-02 02:20:11）以 content-only 模式更新原条目，`-KeepDescription`，未传 `-NotesFile`；Steam 返回 `k_EResultOK`，耗时 5.64 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 65,964,633 bytes，与本地包一致；`time_updated` 1796149212（2026-12-01T18:20:12Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）。
- 简介保持 1.52 时加入的韩语校对致谢（Terrinens），本次未改写；远程简介与发布前逐字一致，SHA-256 `605324CAD7397888DF1966A5BDDC9304CFE82FCE501F91AEFCE78F7DC0E4B098`。
- 证据：`dist/workshop-1.54/`（`release-files.json`、`package.json`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-before.json`、`remote-after.json`、`runtime-cg-night.log`、`runtime-cg-chapter.log`、`runtime-release-qa.log`、`project-check.log`）、`dist/EleanorRomance-1.54.zip`。
- GitHub：本次同步 1.54 源码、测试与发布记录。Nexus 1.54 未打包或上传。
