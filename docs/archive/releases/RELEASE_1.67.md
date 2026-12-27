# 1.67 CG 舞台对白层与隐藏对白修正

2026-12-27 15:29:40（北京时间）已发布到原 [Steam 创意工坊条目 3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。[中英双语更新说明](../../WORKSHOP_CHANGELOG_1.67.txt)随内容提交。本版补齐 1.66 发布时留在工作区的 CG 舞台底图与隐藏对白修订（`CgStageBackdrop` 原生 Canvas 承载改造），并纳入其后续修订与测试断言。

## 玩家可见的变化

- 全屏 CG 舞台的底图与「隐藏对白／显示对白」按钮改挂到游戏原生对白画布（`DialogUIManager` 原生气泡所在 Canvas，临时排序 29000 并在关闭时还原），不再创建独立 Overlay Canvas，也不再给原版气泡挂 Canvas／GraphicRaycaster／CanvasGroup 改写透明度与点击。隐藏对白时把底图与按钮移到最上层遮住包括新出现旁白与选项在内的全部对白，显示时移回最底层。
- 点击画面推进改用原生 `DialogUIManager.OnAdvancePressed()`（并关闭教程推进提示），不再反射私有 `OnBubbleClicked`；隐藏对白时点击画面或按键盘／手柄推进先恢复对白再继续（新增 `DialogUIManager.OnAdvancePressed` 前缀补丁 `ChapterStageAdvancePatch`，隐藏时消耗本次推进），不会直接跳掉一句。
- 关闭或重建舞台先 `SetActive(false)` 再销毁遮罩并还原画布排序，立即停止阻挡点击；结局页关闭时先隐藏 `routeRoot` 再销毁，避免挡住随后开始的对白。
- `CgStageBackdrop.Show` 失败时内部清理并返回 false；`ChapterVisits` 不再因底图初始化失败跳过该段对白与选项，而是继续原生对话。`NarrationBox` 移除 `CurrentObject` 与 elevate 调用。
- `tools/test_cg_night_flows.ps1` 新增断言：进入 CG 舞台默认不隐藏对白、隐藏后点击画面恢复、隐藏时推进不消耗台词且首句仍在、`Hide()` 后恢复排序与输入拦截不泄漏。
- 保留 1.66 的 61 格相册与《公主抱约会》重绘、1.65 全路线多镜 CG 舞台与四语言文本整修（4,261 键）。

## 验证

- Release 编译通过，0 警告、0 错误。
- `python tools/check_project.py` 通过：四语言各 4,261 键且键集一致；24 个 CG 章节、850 键检查通过。
- 回归按约定分组独立运行，全部通过：
  - `tools/test_cg_album.ps1`：61 格相册顺序、12 场多镜序列、逐张解锁/旧键兼容与只读查看边界。
  - `tools/test_cg_chapter_flows.ps1`：延期四路线 CG 触发、交易 CG 阶段门槛、E4/E9 收尾日。
  - `tools/test_cg_night_flows.ps1`：13 场线性/分支夜章 CG 序列、隐藏对白恢复与推进拦截、CG 后主位与窗口对白。
  - `tools/test_runtime_flows.ps1 -ReleaseQA` 与 `tools/test_runtime_flows.ps1 -Maid -Dual -Rewrite` 分开运行，均通过。
  - `tools/test_cg_gate.py`：19 项通过。
- `tools/scan_package.ps1` 对正式包与游戏 Managed 通过：扫描 2,009 个方法，`refused=false`、`error=null`、`findings=0`，无新增能力、硬性告警、待定或弃用项。
- 正式包 236 个文件、83,187,045 字节（145 张运行纹理 PNG、82 个高清立绘文件；较 1.66 仅更新二进制与 README／manifest）。

## 发布凭据

本地记录保存在 `dist/workshop-1.67/`。上传的 236 个文件共 83,187,045 字节。Steam 返回 `k_EResultOK`，无需另行接受协议；以 content-only 模式更新条目，`-KeepDescription`，更新说明通过 `-NotesFile docs/WORKSHOP_CHANGELOG_1.67.txt` 提交。远端内容标识由 `5631858199613410822` 更新为 `3719605950523689191`，远端字节数与发布包一致（83,187,045），条目公开（`visibility=0`）、未封禁（`banned=0`）；工坊标题、简介、封面和标签保持不变。

| 文件 | SHA-256 |
| --- | --- |
| `EleanorRomance.dll` | `ED5A12FB970C236A13B477846AE0BB37E62BEE39939228750A542ABC7580D307` |
| `manifest.xml` | `8CBE2018B3E96ACEDAD71D2BC2297E2986420958F15D50B9043647595CC8B734` |
| `README.md` | `74F7A124E3869FBD39CEC14625BB380AEFA33B3B242FD02D5BD2458BE7E78A36` |
| `dist/EleanorRomance-1.67.zip` | `264DD37FB287DA707328BB491D879415CA38CF7B69EF8B8F0C86DBEC270658AB` |
| `docs/WORKSHOP_CHANGELOG_1.67.txt` | `7FC641958E71839F61937FFFBF65472BA5E2CE5EBCE4779A155109CFBD2D6C86` |

发布凭据包括 `publish-result.json`、`publish.log`、`remote-before.json`、`remote-after.json`、`release-files.json`、`package.json`、`package-verification.json`、`package-raw.log`、`native-scan.log`、`compile.log`、`project-check.log`、`test_cg_gate.log` 及各项测试日志。本次没有向本地游戏目录或 Nexus 部署。
