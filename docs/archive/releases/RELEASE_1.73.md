# 1.73 后宫线《恒温水疗池》新章、《皮衣摩托狂飙》第二镜与《莉迪亚邀请》三镜重绘

2027-01-02 12:41:26（北京时间）已发布到原 [Steam 创意工坊条目 3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。[中英双语更新说明](../../WORKSHOP_CHANGELOG_1.73.txt)随内容提交。

## 玩家可见的变化

- 后宫线新增独立夜间 CG 章节《恒温水疗池》（`dual_night_pool`，`dv13 + 3` 晚，第 70 晚）：新增一张 960×540 CG `Textures/Items/er_event_harem_pool_cg.png`；`ChapterVisits` 接入睡前触发、`CgAlbum` 在后宫线相册新增第 9 格（位于《争宠》之后），表情标签同步。
- 《莉迪亚邀请》（`dual_night_bath`）三镜重绘并统一画风（进门迎抱 → 近景侧趴 → 仰卧高潮），`er_event_harem_bath_cg*.png` 三张运行图更新，原键与解锁记录不变；`Art/cg-chapters/dual_night_bath.json` 同步。
- 革命军线《皮衣摩托狂飙》（`rev_ride`）改为双图演出：新增 `Textures/Items/er_event_revolution_ride_cg_2.png`（隧道口刹停邀上后座），CG 后用「切图」在对话中途换图，CG 后对白扩写至 26 句；相册革命军线新增第 16 格。
- 相册四条路线各 16 格（16/16/16/16 = 64 格）；独立 CG 章节 25 场、总计 38 个场景；四语言文本同步（4,260 键）；`CG规划.xlsx` 与 `docs/CG_CURRENT_PLAN.md` 同步。
- 同步工具与文档：`tools/build_cg_chapters.py`（E4 10 章、37 章总表、25 个独立章节）、`tools/cg_gate.py` 等 CG 门禁工具（v3.2 反方公诉 / adversarial-qa / 提示门禁 / 诊断）、`skills/game-art-pipeline` 与 `skills/game-dialogue-pipeline` 文档与脚本更新、`AGENTS.md` / `CLAUDE.md` 更新；新增 `Art/archive/dual-night-pool-2027-01-01/`、`Art/archive/harem-bath-2027-01-01/`、`Art/archive/rev-ride-2027-01-01/` 确认 CG 归档。

## 验证

- Release 编译通过，0 警告、0 错误。
- `python tools/check_project.py` 通过：四语言各 4,260 键且键集一致；25 个 CG 章节、903 键检查通过。
- `python tools/build_cg_chapters.py --check-sheet`：37/37 章节标题、ID 与题字匹配。
- 回归按约定分组独立运行，全部通过：
  - `tools/test_cg_album.ps1`：64 格相册顺序（16/16/16/16）、新章节 `dual_night_pool` 与 `rev_ride` 第二镜。
  - `tools/test_cg_chapter_flows.ps1`：延期四路线 CG 触发（含 `dual_night_pool`）、交易 CG 阶段门槛、E4/E9 收尾日。
  - `tools/test_cg_night_flows.ps1`：47 项通过（含 `dual_night_pool`、`rev_ride` 双图切图、DebugPlay 25 章）。
  - `tools/test_runtime_flows.ps1 -ReleaseQA` 与 `tools/test_runtime_flows.ps1 -Maid -Dual -Rewrite` 分开运行，均通过。
  - `tools/test_cg_gate.py`（62 项）、`tools/test_cg_blind.py`（10 项）、`tools/test_cg_legacy_gate.py`（23 项）通过。
- `tools/scan_package.ps1` 对正式包与游戏 Managed 通过：扫描 2,053 个方法，`refused=false`、`error=null`、`findings=0`，无新增能力、硬性告警、待定或弃用项。
- 正式包 239 个文件、85,651,977 字节（较 1.72 新增 2 张运行纹理 PNG，另更新《莉迪亚邀请》三张）；含 148 张运行纹理 PNG、82 个高清立绘文件（21 张完整 PNG + 60 组无损差分 + `index.csv`）。

## 发布凭据

本地记录保存在 `dist/workshop-1.73/`。上传的 239 个文件共 85,651,977 字节。Steam 返回 `k_EResultOK`，无需另行接受协议；以 content-only 模式更新条目，`-KeepDescription`，更新说明通过 `-NotesFile docs/WORKSHOP_CHANGELOG_1.73.txt` 提交。远端内容标识由 `8327418362238932093` 更新为 `6269328968382879479`，远端字节数与发布包一致（85,651,977），条目公开（`visibility=0`）、未封禁（`banned=0`）；工坊标题、简介、封面和标签保持不变。

| 文件 | SHA-256 |
| --- | --- |
| `EleanorRomance.dll` | `4AA5A570C5DB3F5946E89C53CB914E4A7180D2DA68EC6E0D77D0D070E392C4BC` |
| `manifest.xml` | `A0336128B9C726D197D8359E2C073C5D91CD3D58ED5A7463BAC7EB39B297C452` |
| `README.md` | `EC96B180243C1EA72876AF84082BA20A02FEA552155DEAB13478FB600D4BE572` |
| `dist/EleanorRomance-1.73.zip` | `A5ED3222B825F8AC7AC361FC814C82AABAC48FC68E6E2224A4C08B98AB2C3974` |
| `docs/WORKSHOP_CHANGELOG_1.73.txt` | `2837C3C07E508F618E2966CF1BDB1A311E4A2F94404CA8798B042336818D487E` |

发布凭据包括 `publish-result.json`、`publish.log`、`remote-before.json`、`remote-after.json`、`release-files.json`、`package.json`、`package-verification.json`、`package-raw.log`、`native-scan.log`、`compile.log`、`project-check.log`、`test_cg_gate.log`、`test_cg_blind.log`、`test_cg_legacy_gate.log` 及各项 PS 测试日志。本次没有向本地游戏目录或 Nexus 部署。
