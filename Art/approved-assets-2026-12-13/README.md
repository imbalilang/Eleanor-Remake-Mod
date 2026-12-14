# 正式美术资源变更 · 2026-12-13

已写入项目的 [常规资源](../../Textures/Items/) 和 [高清源图](../../PortraitsHD/)。对照 1.61 发布包，替换 22 张 PNG，新增 16 张 PNG。逐文件来源、改动前后 SHA-256 和变化范围见 [approved.json](approved.json)。已随 [1.62 相册版](../../docs/archive/releases/RELEASE_1.62.md) 发布到创意工坊，未安装到本地游戏目录。

## 剧情 CG

| 场景 | 1.61 原图 | 正式资源 | 局部改动 |
| --- | --- | --- | --- |
| E3-08 黄金体验 | [原图](../runtime-audit-1.61-2026-12-12/originals/Textures/Items/er_event_maid_encore_cg.png) | [当前图](../../Textures/Items/er_event_maid_encore_cg.png) | 调整双菱耳坠和虹膜色，共 1,345 像素 |
| E1-07 红心 Kiss | [原图](../runtime-audit-1.61-2026-12-12/originals/Textures/Items/er_event_love_heart_kiss_cg.png) | [当前图](../../Textures/Items/er_event_love_heart_kiss_cg.png) | 清理耳垂附近的金色残点，共 269 像素 |

使用已确认的 960×540 PNG，沿用原资源键与字幕位置。其余 34 张 CG 和全部 3 张物品图标均与 1.61 一致。三阶段橱窗奖励继续使用[荐店铭牌](../../Textures/Items/er_lydia_recommendation_plaque.png)。

## 立绘差分

| 服装 | 变更 | 表情 |
| --- | --- | --- |
| 常服 2 | 新增 6 组 | 严肃、温柔、生气、悲伤、坚定、傲娇 |
| 常服 3 | 新增 2 组 | 悲伤、严肃 |
| 早期常服、无耳饰常服、拾荒装、革命军正装 | 各替换 2 组 | 温柔、悲伤 |
| 革命军战术背心 | 替换 2 组 | 温柔、受伤 |

每组包括 288×212 常规图和 1470×1070 高清源图。21 张基础立绘没有改动。常服 2、3 使用各自底图及[高清索引](../../PortraitsHD/index.csv)的锚点，缺少某一表情时回到同套默认像。章节对白改用两位数字检索表情键。

## 校验

- [资源核验](verify.py)逐一比对工作区、认可稿记录和 1.61 基线。高清打包后为 21 张底图和 60 张无损差分。两档轮廓、锚点和打包还原均通过。
- 编译通过，16 场的 55 条标签离线命中，包含 5 次复位。章节、夜间流程测试和本地检查包扫描通过。未在 Unity 中试跑。
- 发布时以项目正式目录为输入。试作文件、对比包和 [1.61 原图备份](../runtime-audit-1.61-2026-12-12/originals/)均不进入构建。

在项目根目录复查当前资源及编译后的对白调用。

```powershell
python -X utf8 Art/approved-assets-2026-12-13/verify.py
pwsh -NoProfile -File Art/runtime-audit-1.61-2026-12-12/probe_cues.ps1 -AssemblyPath bin/Release/EleanorRomance.dll -RequireMatch
```
