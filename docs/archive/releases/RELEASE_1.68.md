# 1.68 相册按钮色调修正与调试入口补全

2026-12-28 02:44:31（北京时间）已发布到原 [Steam 创意工坊条目 3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。[中英双语更新说明](../../WORKSHOP_CHANGELOG_1.68.txt)随内容提交。

## 玩家可见的变化

- 埃莉诺相册重建路线列表时，按钮不再从白色淡入：在赋色前先把按钮正常色调写入 `CanvasRenderer`（`src/CgAlbumView.cs`），并在 `tools/test_cg_album.ps1` 增加装配检查断言。
- 新增仅 `dev.txt` 启用时出现的 F9 调试入口：`ChapterVisits.DebugPlay(id)` 统一入口可直达全部 24 个 CG 章节，按原触发方式启动（睡前窗口对话、营业交易客人、闭店来访），每次先重置路线状态到该章最小前置；运行中或弹窗中调用会被拒绝。同步补全后宫线 v2 全部 13 场（`dv02/04/05/07/08/09/11/12`）、侍从线 v2 全部 20 场（第 8、13–17、20、21、23、24、29、30 章）、革命军线 v2 全部 11 段按钮；`docs/TESTING_CONSOLE.md` 同步更新。
- 内部 CG 质检工具更新（此前已入库的 `80809d7`、`b741792`）：像素分级复核（5/5 AUTO、4/5 REVIEW、≤3/5 DEEP_REVIEW）、`author-preview`/`reassess` 复评命令、`cg-reviews` 独立复评与停轮账本只读、发色光照感知诊断、QA 板读取 JSON 像素报告；不影响正常游玩。
- 保留 1.67 的 CG 舞台对白层与隐藏对白修正、1.66 的 61 格相册与《公主抱约会》重绘、1.65 的全路线多镜 CG 舞台等全部内容（四语言 4,261 键）。

## 验证

- Release 编译通过，0 警告、0 错误。
- `python tools/check_project.py` 通过：四语言各 4,261 键且键集一致；24 个 CG 章节、850 键检查通过。
- 回归按约定分组独立运行，全部通过：
  - `tools/test_cg_album.ps1`：61 格相册顺序、逐张解锁/旧键兼容、按钮初始色调顺序等。
  - `tools/test_cg_chapter_flows.ps1`：延期四路线 CG 触发、交易 CG 阶段门槛、E4/E9 收尾日。
  - `tools/test_cg_night_flows.ps1`：13 场线性/分支夜章 CG 序列、隐藏对白恢复与推进拦截；新增 DebugPlay 回归（24 章全部启动、运行中拒绝、《一起醒来》唤醒来日、《共浴》分支 1 与《公主抱约会》闭店完整播放）。
  - `tools/test_runtime_flows.ps1 -ReleaseQA` 与 `tools/test_runtime_flows.ps1 -Maid -Dual -Rewrite` 分开运行，均通过。
  - `tools/test_cg_gate.py`（24 项）、`tools/test_cg_blind.py`（10 项）、`tools/test_cg_legacy_gate.py`（23 项）通过。
- `tools/scan_package.ps1` 对正式包与游戏 Managed 通过：扫描 2,051 个方法，`refused=false`、`error=null`、`findings=0`，无新增能力、硬性告警、待定或弃用项。
- 正式包 236 个文件、83,195,581 字节；与 1.67 文件集相同，仅更新 `EleanorRomance.dll`、`README.md`、`manifest.xml`（145 张运行纹理 PNG、82 个高清立绘文件不变）。

## 发布凭据

本地记录保存在 `dist/workshop-1.68/`。上传的 236 个文件共 83,195,581 字节。Steam 返回 `k_EResultOK`，无需另行接受协议；以 content-only 模式更新条目，`-KeepDescription`，更新说明通过 `-NotesFile docs/WORKSHOP_CHANGELOG_1.68.txt` 提交。远端内容标识由 `3719605950523689191` 更新为 `7868433309329648857`，远端字节数与发布包一致（83,195,581），条目公开（`visibility=0`）、未封禁（`banned=0`）；工坊标题、简介、封面和标签保持不变。

| 文件 | SHA-256 |
| --- | --- |
| `EleanorRomance.dll` | `7047CFB09189FD5CC5BA14A3A13248828FE23FFCA115101ABF0BA2F8D9A8B711` |
| `manifest.xml` | `56F8C618142699B257A5BB5C056744397158B4B584EBC834851ADE36DA4F4CB0` |
| `README.md` | `4CE2FB9F469480761C3C4A9A387D26DD49C690CEBDE63B319B66451D4A18D16F` |
| `dist/EleanorRomance-1.68.zip` | `357933736BF5B04571567EDBDD60237537E697BF37028B50DA53CCFE6834E5C5` |
| `docs/WORKSHOP_CHANGELOG_1.68.txt` | `F4A9A149A092379962896D2FFF49F982306AF1CA55A2F9027351CEA54A6054DB` |

发布凭据包括 `publish-result.json`、`publish.log`、`remote-before.json`、`remote-after.json`、`release-files.json`、`package.json`、`package-verification.json`、`package-raw.log`、`native-scan.log`、`compile.log`、`project-check.log`、`test_cg_gate.log`、`test_cg_blind.log`、`test_cg_legacy_gate.log` 及各项 PS 测试日志。本次没有向本地游戏目录或 Nexus 部署。
