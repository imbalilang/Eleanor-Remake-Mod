# 1.62 埃莉诺相册与表情更新

2026-12-13 19:35:47（北京时间）已发布到原 [Steam 创意工坊条目 3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。[中英双语更新说明](../../WORKSHOP_CHANGELOG_1.62.txt)随内容提交。

## 玩家可见的变化

- 游戏中按 Esc 打开埃莉诺相册。四条路线各有 9 张 CG。玩家在剧情或结局中看到图片后即可收藏，锁定格隐藏标题和画面。相册支持全屏回看、切换图片、隐藏按钮和按 Esc 逐层返回。
- 收藏保存在本机 MOD 数据目录的 `cg_album.txt`，所有存档共享。旧版没有逐张观看记录，从 1.62 开始收集。回看不会触发剧情回调。
- [正式美术变更](../../../Art/approved-assets-2026-12-13/README.md)包含两张 CG 的局部修整，以及 8 组新增和 10 组更新的常规与高清立绘表情。部分 CG 章节的对白表情切换已修复。其余 34 张 CG 和物品图标沿用 1.61 资源。

## 验证

- Release 编译通过，0 警告、0 错误。与相册试玩包逐文件对比，只有 `manifest.xml` 和 `README.md` 不同。
- 四语言各 3,716 键且键集一致。相册检查通过，覆盖 36 张的顺序、重复观看、重载、读写故障恢复与回看隔离。使用模拟界面验证了四种语言下的交互、无效画面过滤和逐层退出，未进行游戏实机验证。
- 剧情回归按两组独立运行，分别为 `-ReleaseQA` 和 `-Maid -Dual -Rewrite`。两组、CG 夜间及章节检查均通过。合并两组会用发布测试的固定返回值覆盖开局特性判定，影响拾荒限制检查。
- 正式包原生扫描检查 1,949 个方法，0 项发现，无新增权限、拒绝、待定或弃用项。81 组常规与高清立绘对应关系及 60 组高清差分还原通过校验。

## 发布凭据

本地记录保存在 `dist/workshop-1.62/`。上传的 211 个文件共 61,972,927 字节。Steam 返回 `k_EResultOK`，无需另行接受协议。远端内容标识更新为 `5940272457211334058`，远端字节数与发布包一致，条目公开。工坊标题、简介、封面和标签保持不变。

| 文件 | SHA-256 |
| --- | --- |
| `EleanorRomance.dll` | `8174001E83C49600E403E264E81E1D97A5C07A3DE3F102C9E25A4A10C1C62F83` |
| `dist/EleanorRomance-1.62.zip` | `1B6E06FB23E9FFD7716DB1A2FC59A60E3A989E6690D4D2E7F4334BCD55851279` |
| `docs/WORKSHOP_CHANGELOG_1.62.txt` | `484389C36B70F1E81D5F25F4317DACB3F78A008F40E62D642F2D9CAA4ACC39C7` |

发布凭据包括 `publish-result.json`、`publish.log`、`remote-before.json`、`remote-after.json`、`release-files.json`、`package-verification.json` 及各项测试日志。本次没有向本地游戏目录、GitHub 或 Nexus 部署。
