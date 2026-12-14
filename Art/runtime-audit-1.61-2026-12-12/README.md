# 1.61 美术资产接管与返修清单

2026-12-12 · [打开逐图审阅台](index.html) · [查文件、用途、哈希与修订来源](inventory.json) · [项目美术入口](../README.md)

> **2026-12-13 已接入**　[项目正式资源](../approved-assets-2026-12-13/README.md)已更新两张局修、18 组差分及对应调用。以下问题与数据记录 1.61 发布时的状态。审阅台从 [1.61 备份](originals/)读取已替换的原图，其余沿用哈希一致的文件。

**先恢复对白表情，再修常服切换。** 1.61 在 16 场对白中丢失 55 条已写好的表情提示。常服 2、3 还会在切换时换掉肩臂和首饰。两项都能复用现有美术。

本次接管检查的范围为本机 1.61 发布包、对应源码与正文、常规和高清源图、历史修订记录及相关候选。文件与程序集结论经过离线验证。构图优先级按**保留现有剧情、角色定稿与台词**评估，供排期使用。检查时尚未替换正式资源。

## 1　1.61 接管时的建议排期

| 顺序 | 工作 | 交付量与验收 |
| --- | --- | --- |
| P0 程序 | 恢复 CG 章节和结局对白的表情提示 | 改一处编号格式。16 场共 55 条命中，包含 5 次复位。无需出图 |
| P1 立绘 | [常服 2](index.html#cp_portrait_eleanor2) 和 [常服 3](index.html#cp_portrait_eleanor3) 各用自己的底图 | 首批按 6 + 2 个表情估算，共 8 对常规与高清稿。切换时臂环、肩、发尾和体态保持不变 |
| P2 CG | 2 张局修已接入，6 张带字幕或前后文复核 | 《黄金体验》和《红心 Kiss》沿用试作 01。复核项确认有问题再开工 |
| P2 立绘 | [拾荒装](index.html#cp_portrait_eleanor_scav) 试修高清面部 | 先比默认、温柔、悲伤三帧。通过后再决定其余 4 套是否跟进 |

审阅台可按路线、处理建议或文件名筛选。打开立绘可切换表情、画质、面部放大和底色。CG 可切中英日韩字幕，有对应候选的条目可原位切换。左右键翻页，Esc 关闭。页面直接读取项目文件，适合在本项目内用浏览器打开。日后更新图片时，请用清单的 SHA-256 区分旧版与新版。

## 2　发布基线中的两处接入问题

### P0　已写的 55 条表情提示都没有挂到对白上

[表情配置](../../Content/cg_expressions_v1.json)覆盖 14 个独立章节与 2 个结局，对应恋爱线 3 条、侍从线 22 条、后宫线 9 条、革命军线 21 条。50 条是情绪，5 条是 `neutral`。影响的是这些场景的**对白立绘**。CG 本身可以正常绑定，其他剧情的表情提示不在这次计数内。

[生成器第 104 行](../../tools/build_expressions.py)用 Python 的 `{index:02d}` 写出两位数。[ChapterVisits.cs 第 603 行](../../src/ChapterVisits.cs) 在 C# 字符串中沿用了这一格式。侍从换装开头第 2 行应查 `er_cg_maid_night_costume_intro_02`，实际末尾是 `_22d`。[PortraitExpression.Apply](../../src/PortraitExpression.cs) 查不到键就返回。建议只将 C# 这一处换成 `{index:D2}`，保留 Python 和生成表。

| 离线对照 | 经 `DialogueFor` 命中 | 手工传入正确键 |
| --- | ---: | ---: |
| 1.61 发布 DLL | 0 / 55 | 55 / 55 |
| 仅在独立副本更换 C# 行号格式并编译 | 55 / 55 | 55 / 55 |

[检测脚本](probe_cues.ps1)逐行检查调用后的标签值。独立章节使用程序集中的真实行序，两个结局按 [ChapterFinales.cs](../../src/ChapterFinales.cs) 的说话人顺序构造测试行。结果证明标签写入已可恢复。仍需在游戏中核对实际换图，重点看换装第 2、4、6、8 行的笑、傲娇、复位、温柔，营业成交段的重置和双人对白的说话人。

### P1　常服 2、3 切换表情时会戴回金臂环

![审阅台的高清源图对照。左侧是常服 2 默认像，右侧是当前复用的严肃表情，双臂多出金饰。](casual-2-hd.png)

上图为审阅台缩览。左边是常服 2 默认像，右边是 1.61 调用的严肃表情。看两侧手臂就能辨认出服饰变化。

[角色调用](../../src/EleanorStory.cs)在第 3 章、警告、艰难、数据盘等场景用到 `eleanor2` 或 `eleanor3`。[表情选择](../../src/PortraitExpression.cs)将两者都映射到 `eleanor1_no_earrings`。这套确实没有耳坠，但它的中性像有金臂环，差分也保留了臂环。切换时使用整张图，导致手臂、肩线和发尾一起变化。打包器能正确还原这张图，所以单靠打包检查会漏掉此问题。

| 对照样本 | 常规图透明度发生改变的像素数 | 高清图透明度发生改变的像素数 |
| --- | ---: | ---: |
| [常服 2 → serious](index.html#cp_portrait_eleanor2) | 743 | 35,862 |
| [常服 3 → sad](index.html#cp_portrait_eleanor3) | 415 | 21,315 |

上表只统计 alpha 通道不同的像素，用于验证外轮廓变化，数据见 [清单](inventory.json) 的 `casual_alias_samples`。臂环由原图并排确认。52 张差分各自与**打包时指定的底图**比较，两档 alpha 均完全一致。

1. 先用现有眉眼和嘴部素材，在两张原底图的面部范围内分别配准。常服 2 首轮拟做 `serious / soft / angry / sad / determined / tsun`，常服 3 做 `sad / serious`。以最终实际触发的标签核定数量。
2. 保留各自下颌、刘海、耳部、肩臂与身体。分别导出常规及高清图，同步 `PortraitExpression.BaseKey`、[打包底图映射](../../tools/pack_hd_portraits.py)与 [高清索引](../../PortraitsHD/index.csv)。未制作的表情回到本套底图。
3. 以 `er_v06_c03_n001_02`、`er_v06_c05_n001_02` 和复位提示 `er_v06_c12_b001_05` 作为抽查入口。连续播放默认→表情→默认，面部允许区外的可见像素、完整 alpha、锚点和像素比例均保持不变。

## 3　36 张 CG 的取舍

| 路线 | 试替换 | 重构 | 局修 | 复核 | 保留 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 恋爱线 E1 | 0 | 0 | 1 | 3 | 5 |
| 侍从线 E3 | 0 | 0 | 1 | 0 | 8 |
| 后宫线 E4 | 0 | 0 | 0 | 1 | 8 |
| 革命军线 E9 | 0 | 0 | 0 | 2 | 7 |
| **总计** | **0** | **0** | **2** | **6** | **28** |

编号沿用[现行 CG 排期表](../../docs/CG_CURRENT_PLAN.md)。全部 36 项的图、台词、文件键和意见见[逐图审阅台](index.html)。以下按返修价值排序。

### 2 张局修已接入工作区

| 场景 | 修哪里 | 留住什么 |
| --- | --- | --- |
| [E1-07 红心 Kiss](index.html#love_trade_kiss) | 以左上为原点，画面右侧耳垂附近约 (748, 265) 有一小块金色，易被读成耳钉。核对发丝后收掉残点 | 白裙的无耳饰造型、爱心眼与特写 |
| [E3-08 黄金体验](index.html#maid_night_encore) | 与[上层舞会](index.html#v2_a4c3)对照，双菱耳坠仅见单菱，虹膜偏黄。先分辨发丝遮挡和暖光，按同场礼服修可见结构 | 暖灯、礼服、视线和表演距离 |

### 6 张先复核，不排整图重画

- **动作发生在哪一句。** [E1-04 初拥](index.html#love_night_supper)点唇、拢发可以读作拥抱前的邀请。[E9-04 第一次杀人](index.html#v2_r3c1)的[制作记录](../../docs/cg_prompt_archive/2026-11-20/eleanor_revolution_first_kill_pixel_v2.txt)明确移除了店主肩膀，而[现行正文](../../Content/revolution_v2.json)已写到靠肩。先试在靠近之前亮单人图，保留自护动作和眼泪，与[门外重逢](index.html#v2_r4c4)区分。
- **空间和受力。** [E1-05 公主抱约会](index.html#love_day_promenade)缺少明显承托，若连读仍像坐姿，用视线高度、画边肩背或裙褶提示受力。[E4-04 点头](index.html#dv13)先对照骰子图的柜台方位，若仍误读为店内，只换远景。
- **缩放和控件。** [E1-08 共浴](index.html#love_night_bathhouse)检查脸颊和上臂颗粒，保留水面反光。[E9-08 按摩 Play](index.html#rev_night_barracks)右下按钮可能压到前臂，预览未遮脸。台词在按摩开始前，不补另一双手。

### 28 张保留

- [E3-06 兔女郎 Play](index.html#maid_night_costume) 保留原图与左下字幕。四轮改稿均已撤下，停止改版。
- [E9-07 皮衣 Play](index.html#rev_night_jacket) 和 [E9-05 出发前夜](index.html#rev_night_departure) 已经两轮试稿，作者决定保留 1.61 原图。
- [E9-01 坐在窗沿](index.html#rev_trade_sill) 用半身取景避开腿部和窗台的穿插，由俯视的目光与正文交代高度。
- [E4-07 双人接吻](index.html#dual_night_fireworks) 省略唇线，给亲吻的程度留出想象空间。补画上下唇会让动作读成轻触。

包括四张结局图。可用[看书害羞](index.html#love_night_book)校准近景表演，用[上层舞会](index.html#v2_a4c3)校准礼服和耳坠，用[骰子](index.html#dual_trade_dice)校准双人站位，用[旧伤](index.html#rev_trade_wrist)校准手和道具的关系。[争宠](index.html#dual_trade_brooch)保留已修正拇指的版本。[索菲娅做饭](index.html#love_a2_01)已经是炉边留饭，文件名里的 `water_cut` 与早期资料里的递水不再决定画面。

## 4　其余立绘、奖励与封面

- **高清面部先试一套。** [拾荒装](index.html#cp_portrait_eleanor_scav)默认像的眼睛较圆、腮红明显，切到 `soft` 或 `sad` 时眼尾拉长，眼线变细，刘海遮挡也有变化。先保留授权底图，只校差分面部的眼角、发尖、鼻光和肤色过渡。以同一表情在 288×212 下能读出情绪、高清下切换不换脸为准。[早期常服](index.html#cp_portrait_eleanor1)、[无耳饰常服](index.html#er_portrait_eleanor_casual_no_earrings_female_beauty)、[革命军正装](index.html#cp_portrait_eleanor_rev)、[战术背心](index.html#er_portrait_eleanor_revolution_undersuit_female_beauty)随后复用验收方法。
- **控制新增表情数量。** 女仆与礼服先保留。1.58 主动精简了表情，莉迪亚、索菲娅和多套服装当前使用默认像。4 张 `_vanilla` 按兼容资源保留。若后续另排扩展，优先[白裙私服](index.html#er_portrait_eleanor_love_intimate_female_beauty)，它覆盖看书、壁咚、初拥、公主抱、红心、共浴的来访和婚礼前对白。先写明触发行再出图。
- **手镯、吊坠和封面。** [手镯](index.html#eleanor_bracelet)可见行 18–44 在实际截取的 16–47 行内，[吊坠](index.html#eleanor_locket)保留现有轮廓。[封面](index.html#preview)保留人物，检查商店缩图下第二行标题的可读性。当前为繁体字形，若需要简体版可单改字层。

## 5　接管基线与来源

| 位置 | 1.61 确认内容 | 包内核对 |
| --- | --- | --- |
| [Textures/Items](../../Textures/Items/) | 112 张。21 张基础像和 52 张表情均为 288×212 RGBA，36 张 CG 为 960×540 RGB，另有 3 张 64×64 RGBA 图标 | 与 ZIP 内同路径文件逐字节一致 |
| [PortraitsHD](../../PortraitsHD/) | 73 张 1470×1070 RGBA 高清源图，含 21 张底图和 52 张差分，与常规键一一对应 | 21 张完整底图和 52 张裁切差分。索引、锚点、像素比例、范围和变化区像素均通过校验，全部可无损还原 |
| [preview.png](../../preview.png) | 1 张 768×768 发布封面 | 与 ZIP 内文件一致。合计 **186 个 PNG 文件**，同一立绘的两档分别计数 |

36 张 CG 分布在 24 个独立章节、8 个主线事件、4 个结局。`er_ending_revolution_cg` 实际用于 `v2_r4c4`《门外》，革命军结局用 `er_ending_revolution_knock_cg`。E2 朋友结局沿用原生结束流程。按场景判断用途，避免按文件名前缀补错图。

与 [1.56 登记](../../docs/美术资源登记_1.56_2026-12-03.json)相比，每档移除 42 张表情，剩下的 52 张两档都更新过。21 张底图的两档、36 张 CG 和 3 张图标哈希未变。精简见[1.58 发布说明](../../docs/archive/releases/RELEASE_1.58.md)。1.61 的 52 张由 6 套各 8 张和战术背心 4 张组成。高清 PNG 合计从源图 75,585,922 字节降至包内 PNG 载荷 29,433,792 字节。

**返修前先找最后一次修订。** [清单](inventory.json)的 `cg` 记录场景、调用文件、验收资料及最终哈希依据。33 个带资产键的 `APPROVED.json` 中，17 个哈希直接匹配，15 个经[耳饰修订清单](../earring-continuity-2026-11-27/retouch_manifest.json)衔接，另 1 个由《争宠》拇指修订衔接。其余 3 张里，《看书害羞》《第一场演出》有其他修订记录，《索菲娅做饭》找到同字节预览，仍需补母图与导出记录。

历史记录里有 19 个 `master.size` 为 1672×941，也有 960×540 的局修图和未记录尺寸的条目。运行图尺寸统一，历史母图的制作方法各异。返修时保留最终修订，按[当前画风合同](../../docs/CG_STYLE_CONTRACT.md)和[导出标准](../../docs/CG_RUNTIME_EXPORT_STANDARD_2026-11-23.md)核验新稿。部分母图、候选及参考图只在本机工作区可见，换机之前应单独核对归档完整性。

## 6　复查方法与局限

在项目根目录运行。清单检查需要本地 1.61 ZIP、历史美术记录、Python 与 Pillow。表情检查需要 PowerShell 7、游戏 Managed 目录和未修改的发布 DLL。以下命令只做检查。

```powershell
python -X utf8 Art/runtime-audit-1.61-2026-12-12/inventory.py
pwsh -NoProfile -File Art/runtime-audit-1.61-2026-12-12/probe_cues.ps1
```

- [inventory.py](inventory.py) 默认对照现有清单，遇到变动会报出差异。`--write` 只用于明确要重建此版本快照时。旧 `audit_art_assets.py` 对部分文件按前缀误分，`check_expression_jaws.py` 的旧批次范围也不足以覆盖现行表情。
- [probe_cues.ps1](probe_cues.ps1) 可带 `-AssemblyPath` 指向待测 DLL，修复后加 `-RequireMatch` 将任一漏配视为失败。本次独立构建放在本机忽略目录 `dist/art-check-1.61-D2/`，没有覆盖发布 DLL。发布 ZIP 与 DLL 的完整 SHA-256 见清单头部和[发布记录](../../docs/archive/releases/RELEASE_1.61.md)。
- 审阅台根据 [StoryCgOverlay.cs](../../src/StoryCgOverlay.cs) 和 [EndingPageUI.cs](../../src/EndingPageUI.cs) 模拟 16∶9 显示。32 张事件图中 8 张字幕在左上，24 张在左下，结局文字单独置于图下。浏览器字体、换行、立绘锚点与 Unity 可能不同。已离线检查素材和四语预览，尚未实机确认最终遮挡、切图瞬间及不同分辨率的观感。
