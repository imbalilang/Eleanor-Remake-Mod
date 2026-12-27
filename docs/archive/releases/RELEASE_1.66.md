# 1.66 相册逐张解锁与《公主抱约会》场景重绘

2026-12-27 15:19:29（北京时间）已发布到原 [Steam 创意工坊条目 3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。[中英双语更新说明](../../WORKSHOP_CHANGELOG_1.66.txt)随内容提交。

## 玩家可见的变化

- Esc 菜单中的埃莉诺相册改为每张 CG 单独一格：恋爱线 15 格、侍从线 16 格、后宫线 15 格、革命军线 15 格，共 61 格。12 场多镜场景按剧情顺序编号（01、02、03），每张图单独解锁、计数和回看；旧存档解锁记录与原有解锁键保留（如《双人接吻》的原接吻特写仍为第 2 帧）。
- 相册入口改为 `CgAlbumMenu` 克隆 Esc 菜单原生 `ButtonOption` 行并挂在「设置」按钮正下方，替换原持久监听器与本机化组件；相册固定为 4 列布局（每路线 4×4 网格）。
- 恋爱线《公主抱约会》（`love_day_promenade`）重绘为封顶的下层区金属商街、暖色橱窗与冷暗金属顶板，埃莉诺耳垂无饰物并细化暖棕像素线条；`Textures/Items/er_event_love_promenade_cg.png` 更新为作者确认的场景校准版（960×540，787,683 字节）。
- 1.65 的全路线 12 场多镜 CG 舞台、「隐藏对白／显示对白」按钮与四语言文本整修（4,261 键）保留；1.62–1.64 内容不变。
- 同步文档：`README.md`（1.66 节、MOD 版本、当前状态计数）、`docs/CG_CURRENT_PLAN.md`（37 个场景、61 格）、`docs/INDEX.md` 与 `docs/archive/README.md`。同批提交包含 CG gate 的 `scene_edit` 场景校准流程（`tools/cg_gate.py`、`tools/test_cg_gate.py`）与 `skills/game-art-pipeline/scripts/pose_diff_audit.py` 的肖像边缘框/重复眼角修正。

## 验证

- Release 编译通过，0 警告、0 错误。
- `python tools/check_project.py` 通过：四语言各 4,261 键且键集一致；24 个 CG 章节、850 键检查通过。
- 回归按约定分组独立运行，全部通过：
  - `tools/test_cg_album.ps1`：61 格相册顺序（15/16/15/15）、12 场多镜序列、逐张解锁/旧键兼容、分支跳过、编号与只读查看边界、原生命令行克隆/监听器替换/布局清理。
  - `tools/test_cg_chapter_flows.ps1`：延期四路线 CG 触发、交易 CG 阶段门槛、E4/E9 收尾日。
  - `tools/test_cg_night_flows.ps1`：13 场线性/分支夜章 CG 序列、交易立绘、CG 后主位与《侍从店长》窗口对白。
  - `tools/test_runtime_flows.ps1 -ReleaseQA` 与 `tools/test_runtime_flows.ps1 -Maid -Dual -Rewrite` 分开运行，均通过。
  - `tools/test_cg_gate.py`：19 项通过（含 `scene_edit` 场景校准）。
- `tools/scan_package.ps1` 对正式包与游戏 Managed 通过：扫描 2,007 个方法，`refused=false`、`error=null`、`findings=0`，无新增能力、硬性告警、待定或弃用项。
- 正式包包含 145 张运行纹理 PNG（较 1.65 更新 1 张《公主抱约会》，文件数不变）与 82 个高清立绘文件（21 张完整 PNG + 60 组无损差分 + `index.csv`）。

## 发布凭据

本地记录保存在 `dist/workshop-1.66/`。上传的 236 个文件共 83,186,241 字节。Steam 返回 `k_EResultOK`，无需另行接受协议；以 content-only 模式更新条目，`-KeepDescription`，更新说明通过 `-NotesFile docs/WORKSHOP_CHANGELOG_1.66.txt` 提交。远端内容标识由 `5608896018496276282` 更新为 `5631858199613410822`，远端字节数与发布包一致（83,186,241），条目公开（`visibility=0`）、未封禁（`banned=0`）；工坊标题、简介、封面和标签保持不变。

| 文件 | SHA-256 |
| --- | --- |
| `EleanorRomance.dll` | `7CB5A75F94352C32750358A5B4CC6B88101D5BB9B37619B465639C98C122B2E1` |
| `manifest.xml` | `91372C1269C19C5122481A460E7E70747D923BB146463598094BF2D17D22B68D` |
| `README.md` | `D93AD5C536551AEBE6E6EEBC4ABCEEEA24E4A01283B3B97AD346E568C44C62CD` |
| `dist/EleanorRomance-1.66.zip` | `414BCEAAE8A0FE2DF30FD21126AF54EE81F9A35D764344EF0D591584D315FDB6` |
| `docs/WORKSHOP_CHANGELOG_1.66.txt` | `CF76F8DABC9E9F678EE62AD722D73F8CBE3B08EA1198267EECEDEB30F5BF1734` |

发布凭据包括 `publish-result.json`、`publish.log`、`remote-before.json`、`remote-after.json`、`release-files.json`、`package.json`、`package-verification.json`、`native-scan.log`、`compile.log`、`project-check.log`、`test_cg_gate.log` 及各项测试日志。本次没有向本地游戏目录或 Nexus 部署。

注：打包所用的 Release 构建同时包含了当时工作区已保存的 CG 舞台底图原生 Canvas 承载改造首版（`CgStageBackdrop` 及配套的 `ChapterVisitHooks`、`ChapterVisits`、`NarrationBox`、`EndingPageUI` 改动）；该改造的后续修订仍留在工作区，未纳入本次 GitHub 提交。已发布的 1.66 二进制通过了本页列出的全部离线回归与原生扫描。
