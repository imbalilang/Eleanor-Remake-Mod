# 1.74 原版世界观联动对白、下层熟客递信与结局后世界里程碑

2027-01-02 19:59:26（北京时间）已发布到原 [Steam 创意工坊条目 3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。[中英双语更新说明](../../WORKSHOP_CHANGELOG_1.74.txt)随内容提交。

## 玩家可见的变化

- 新增只读的原版世界观联动（`src/WorldContext.cs`）：读取原版声望（下层/上层/治安部/黑市/革命军）、现金、店铺设施与网络升级、起始天赋、治安证据与通缉值、警报器、原版支线里程碑（营养果种子、杰克逊投资、塞尔皮科信、屠夫）等，归并为叙事标签；在共同线（c01、c04×2、c10、c13×3、c14、c21）、恋爱线（`la2_s1_common_clout`）、后宫线（`dv04`、`dv05`×3、`dv06`×6、`dv09`、`dr_daily_6_open_ul`）、侍从线 v2（8 处）、革命军线 v2（5 处）触发对应对白变体，共 37 个对白块，不改变任何游戏机制与数值。
- 首次威胁来访前（共同线/侍从线第 14 章或后宫线 `dv04`）且街面威望足够时，新的「下层熟客」（新说话人 `Neighbor` / `er_name_neighbor`，下层熟客 / Lower-Level Regular）在柜台前递信，属一次性来访（`world.ll_tipoff`，标记 `er.world.ll_tipoff_done`）。
- 结局后日常：新增 3 个世界状态变体（`love_daily_1_ul`、`maid_daily_1_ll`、`maid_daily_2_estab`）与 5 场一次性世界里程碑来访（`world_ll_pillar`、`world_ul_household`、`world_property_paid`、`world_seeds_freed`、`world_npc_echo`）；`PostEndingDaily.TryCreateWorldMilestoneClient` 供四条路线共用。
- F9 调试新增「测试：打印原版世界观联动状态」「测试：世界观联动·街坊递信」两个按钮（`DebugTools.cs`）；新增离线回归 `tools/test_world_linkage.ps1`。
- 四语言文本同步（4,813 键），新增 `tools/en_v06_part_world.json` 与 `docs/dialogue-audit/review.py`；保留 1.73 及更早全部内容。

## 验证

- Release 编译通过，0 警告、0 错误。
- `python tools/check_project.py` 通过：四语言各 4,813 键且键集一致；内容块 149、内容行 766；结局后日常 20 场；25 个 CG 章节检查不变。
- 回归按约定分组独立运行，全部通过：
  - `tools/test_world_linkage.ps1`：全部 WorldContext 标签、三阶段对白变体、威胁前递信调度、`dv06` 持枪/警报隔离、革命军安全守卫与 5 场结局后世界里程碑通过。
  - `tools/test_cg_album.ps1`、`tools/test_cg_chapter_flows.ps1`、`tools/test_cg_night_flows.ps1` 通过。
  - `tools/test_runtime_flows.ps1 -ReleaseQA` 与 `tools/test_runtime_flows.ps1 -Maid -Dual -Rewrite` 分开运行，均通过。
  - `tools/test_cg_gate.py`（62 项）、`tools/test_cg_blind.py`（10 项）、`tools/test_cg_legacy_gate.py`（23 项）通过。
- `tools/scan_package.ps1` 对正式包与游戏 Managed 通过：扫描 2,112 个方法，`refused=false`、`error=null`、`findings=0`，无新增能力、硬性告警、待定或弃用项。
- 正式包 239 个文件、85,933,784 字节；与 1.73 文件集相同（无新增/删除纹理），仅更新 `EleanorRomance.dll`、四语 `Localization/*.csv`、`README.md`、`manifest.xml`。

## 发布凭据

本地记录保存在 `dist/workshop-1.74/`。上传的 239 个文件共 85,933,784 字节。Steam 返回 `k_EResultOK`，无需另行接受协议；以 content-only 模式更新条目，`-KeepDescription`，更新说明通过 `-NotesFile docs/WORKSHOP_CHANGELOG_1.74.txt` 提交。远端内容标识由 `6269328968382879479` 更新为 `8577083346779325616`，远端字节数与发布包一致（85,933,784），条目公开（`visibility=0`）、未封禁（`banned=0`）；工坊标题、简介、封面和标签保持不变。

| 文件 | SHA-256 |
| --- | --- |
| `EleanorRomance.dll` | `5557C2D2134AE57DF2659CA4BEAA5467B564BD18A5AD56A3E4B7CA915EFBD2EE` |
| `manifest.xml` | `D6A5BA7B5133300F7AA6CB81116808127F42D613899B30AD19C487D1340F1214` |
| `README.md` | `C6A39E365ADEB8033488BE814809DA887ABF252A11FF3047C9B0116F2B854C67` |
| `dist/EleanorRomance-1.74.zip` | `F89622FA7EDC5CA62E5D7BF176DE473DD2F6AC7C1A31359E90F99BC51747E15F` |
| `docs/WORKSHOP_CHANGELOG_1.74.txt` | `79762EBB29543289C5BEEDCB53F618DA9296A2AB36DB153EF602B693919AE975` |

发布凭据包括 `publish-result.json`、`publish.log`、`remote-before.json`、`remote-after.json`、`release-files.json`、`package.json`、`package-verification.json`、`package-raw.log`、`native-scan.log`、`compile.log`、`project-check.log`、`test_cg_gate.log`、`test_cg_blind.log`、`test_cg_legacy_gate.log` 及各项 PS 测试日志。本次没有向本地游戏目录或 Nexus 部署。
