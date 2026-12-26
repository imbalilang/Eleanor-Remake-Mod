# 1.65 全路线多镜 CG 舞台、相册分镜回放与文本整修

2026-12-27 02:10:09（北京时间）已发布到原 [Steam 创意工坊条目 3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。[中英双语更新说明](../../WORKSHOP_CHANGELOG_1.65.txt)随内容提交。本版同时整理了 GitHub `main` 上 1.64 之后的工作区内容（`4cb57ab` 对话整修与本地多镜 CG 制作分支），并解决了 `Content/CG章节/E1、E3、E9` 及对应本地化文件的合并冲突：保留本地为多镜 CG 新增的文案改动与台词，同时沿用主线对白整修的其余修订。

## 玩家可见的变化

- 四条路线 12 场亲密 CG 章节升级为「全屏 CG 舞台」多镜演出：CG 铺满全屏，对白、选项与旁白叠在画面上；剧情推进时画面自动切到下一张分镜。对白栏右上方新增「隐藏对白／显示对白」按钮。
- 新增 25 张亲密 CG 分镜并对多条路线旧 CG 重绘、统一画风；共 37 格相册、61 张运行 CG（56 张事件 CG + 5 张结局 CG）：
  - 恋爱线：《埃莉诺的初拥》《一起醒来》各三镜线性；《共浴》按分支切入对应分镜（`_cg_2`／`_cg_3`）。
  - 侍从线：《主从 Play》卷帘门三镜、《兔女郎 Play》红帘三镜、《黄金体验》三镜；新增《改裙与围裙》相册格，共 10 格。
  - 后宫线：《莉迪亚邀请》《双人接吻》《双人床上邀请》各三镜。
  - 革命军线：《出发前夜》《皮衣 Play》《按摩 Play》各三镜。
- 相册多镜章节按剧情顺序回放已解锁分镜，一章多图仍占一格；侍从线超过 9 格自动采用 4×3 布局；旧存档解锁记录与原有解锁键保留（如《双人接吻》原接吻特写仍是第 2 帧）。
- CG 章节、恋爱线、后宫线、侍从线、革命军线、经营界面对白与旁白整修；简体中文 / English / 日本語 / 한국어 四语言同步更新（共 4,261 键）。
- 保留 1.62 埃莉诺相册与立绘表情更新，1.63/1.64 的 CG 章节顺序触发、第 75 天截止移除与《侍从店长》窗口立绘修正。

## 验证

- Release 编译通过，0 警告、0 错误。
- `python tools/check_project.py` 通过：四语言各 4,261 键且键集一致；24 个 CG 章节、850 键检查通过。
- 回归按约定分组独立运行，全部通过：
  - `tools/test_cg_album.ps1`：37 格相册顺序、多镜条目的旧键兼容、分支解锁与有序回放。
  - `tools/test_cg_chapter_flows.ps1`：延期四路线 CG 触发、交易 CG 阶段门槛、E4/E9 收尾日。
  - `tools/test_cg_night_flows.ps1`：13 场线性/分支夜章 CG 序列、交易立绘、CG 后主位与《侍从店长》窗口对白。
  - `tools/test_runtime_flows.ps1 -ReleaseQA` 与 `tools/test_runtime_flows.ps1 -Maid -Dual -Rewrite` 分开运行，均通过。
- `tools/scan_package.ps1` 对正式包与游戏 Managed 通过：扫描 2,009 个方法，`refused=false`、`error=null`、`findings=0`，无新增能力、硬性告警、待定或弃用项。
- 正式包包含 145 张运行纹理 PNG（较 1.62 新增 25 张 CG，0 删除）与 82 个高清立绘文件（21 张完整 PNG + 60 组无损差分 + `index.csv`）。

## 发布凭据

本地记录保存在 `dist/workshop-1.65/`。上传的 236 个文件共 83,141,084 字节。Steam 返回 `k_EResultOK`，无需另行接受协议；以 content-only 模式更新条目，`-KeepDescription`，更新说明通过 `-NotesFile docs/WORKSHOP_CHANGELOG_1.65.txt` 提交。远端内容标识由 `3261290637731022489` 更新为 `5608896018496276282`，远端字节数与发布包一致（83,141,084），条目公开（`visibility=0`）、未封禁（`banned=0`）；工坊标题、简介、封面和标签保持不变。

| 文件 | SHA-256 |
| --- | --- |
| `EleanorRomance.dll` | `C4CA413B5E5F56AD726B11B9B8FD0F524300A6351704074784BE4351917B2AFE` |
| `manifest.xml` | `5B1560B5A5A56A243407F47FB458C9F0F25BA08C9B1A6E688CB12395C3DE9062` |
| `README.md` | `6BE79943BBBA7FADF672DC290AB0A0183B9BB81B5268E75E4D8D7B399D61F233` |
| `dist/EleanorRomance-1.65.zip` | `E6538F027373C34EC39AC6B6738468CF490460A2C23373D653904BF50780B5BA` |
| `docs/WORKSHOP_CHANGELOG_1.65.txt` | `C9911821D5840457E2590F2B1F356710DFC0D838A3D717F674F92932073AB094` |

发布凭据包括 `publish-result.json`、`publish.log`、`remote-before.json`、`remote-after.json`、`release-files.json`、`package.json`、`package-verification.json`、`native-scan.log`、`compile.log`、`project-check.log` 及各项测试日志。本次没有向本地游戏目录或 Nexus 部署。
