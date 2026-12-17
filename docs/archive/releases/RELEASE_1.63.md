# 1.63 CG 章节顺序触发与侍从店长窗口修复

2026-12-16 00:22:12（北京时间）已发布到原 [Steam 创意工坊条目 3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。[中英双语更新说明](../../WORKSHOP_CHANGELOG_1.63.txt)随内容提交。

> 此 1.63 上传随后由 [1.64 发布记录](RELEASE_1.64.md) 取代；1.64 以相同内容提升版本号，确保玩家侧检测到更新。

## 玩家可见的变化

- 四条路线的 CG 章节改为按剧情阶段与顺序触发，不再受固定日期窗口限制。主线或路线推进较晚时，后续 CG 章节仍会依次出现，不会因超过原定日期而被跳过；营业交易与夜间/闭店 CG 均保持原有顺序与间隔。
- 移除第 75 天的结局后 CG 截止限制。后宫线与革命军线较晚完成结局后，仍能依次进入浴室、胸针、烟火、旅馆及夹克、营房 CG。
- 修复侍从线第 3 张 CG《侍从店长》`maid_trade_shopkeeper` 的窗口立绘：
  - 普通男客人不再复用埃莉诺叔叔／黑市角色共用的 `maleBM5`，改用通用下层区男性立绘 `maleLower1`；读档恢复同样按新映射处理。
  - 成交并播放 CG 后，收尾对白把埃莉诺提升到窗口主位，不再让男客人停留在窗口主位。
- 不修改剧情文本、本地化、路线、选项或结局；保留 1.62 的埃莉诺相册与立绘表情更新。

## 验证

- Release 编译通过，0 警告、0 错误。与 1.62 包逐文件对比，文件集合与总字节数相同（211 文件、61,972,927 字节），仅 `EleanorRomance.dll`、`README.md`、`manifest.xml` 的 SHA-256 变化。
- `python tools/check_project.py` 通过：四语言各 3,716 键且键集一致；24 个 CG 章节、359 键检查通过。
- 回归按约定分组独立运行，全部通过：
  - `tools/test_cg_chapter_flows.ps1`：延期四路线 CG 触发、交易 CG 阶段门槛、E4/E9 收尾日与《侍从店长》售后不再重复触发。
  - `tools/test_cg_night_flows.ps1`：交易立绘期望更新为 `maleLower1`，并断言《侍从店长》CG 后对白中埃莉诺使用主说话位。
  - `tools/test_cg_album.ps1`：36 张相册顺序、解锁、重载与容错。
  - `tools/test_runtime_flows.ps1 -ReleaseQA` 与 `tools/test_runtime_flows.ps1 -Maid -Dual -Rewrite` 分开运行，均通过。
- `tools/scan_package.ps1` 对正式包与游戏 Managed 通过：扫描 1,951 个方法，`refused=false`、`error=null`、`findings=0`，无新增能力、硬性告警、待定或弃用项。
- 高清立绘打包 81 组（21 张完整 PNG + 60 组无损差分）及 `index.csv` 共 82 个文件。

## 发布凭据

本地记录保存在 `dist/workshop-1.63/`。上传的 211 个文件共 61,972,927 字节。Steam 返回 `k_EResultOK`，无需另行接受协议；以 content-only 模式更新条目，`-KeepDescription`，更新说明通过 `-NotesFile docs/WORKSHOP_CHANGELOG_1.63.txt` 提交。远端内容标识由 `5940272457211334058` 更新为 `1686160893783336113`，远端字节数与发布包一致（61,972,927），条目公开（`visibility=0`）、未封禁（`banned=0`）；工坊标题、简介、封面和标签保持不变。

| 文件 | SHA-256 |
| --- | --- |
| `EleanorRomance.dll` | `7193B77CDF9326A99227B19F0746411A42FDE6CF4AD1C67AC2607516D15A2BE4` |
| `manifest.xml` | `61DA1054D98618D36DFDC450476BC439F369AD21D87DA5942A33709B2711938C` |
| `README.md` | `6D9D83F4EE74334C1A86A8EC56101E49F86C618C8A25737AF611DF86D5ACAA57` |
| `dist/EleanorRomance-1.63.zip` | `7625A14924DE6774FEDF9C3F0E57DC68609F10111993342E2E534EB2BDB34CE4` |
| `docs/WORKSHOP_CHANGELOG_1.63.txt` | `4656C754AD60578BD77890F3C37A5241C05A6DFC88E650665C712701D8B16A73` |

发布凭据包括 `publish-result.json`、`publish.log`、`remote-before.json`、`remote-after.json`、`release-files.json`、`package.json`、`package-verification.json`、`native-scan.log`、`compile.log`、`project-check.log` 及各项测试日志。本次没有向本地游戏目录、GitHub 或 Nexus 部署。
