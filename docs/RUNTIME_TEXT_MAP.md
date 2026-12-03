# 实装逻辑与文案调用图（v1.56 源码核对）

状态：工作参考，2026-12-03 按 v1.56 工作区源码与 `Content/` 核对更新。不是规则文档，不替代 [PROJECT_PRINCIPLES.md](PROJECT_PRINCIPLES.md) 或 `CLAUDE.md`。用途：在改文案、排 CG 或调查文本问题前，先确认“这段字在哪里、经过谁、最后怎么上屏”。

## 1. 端到端链路

```
Content/*.json ─────────────────────┐
Content/CG章节/E*.md + cg_chapters_en.json ─┼─ tools/build_content.py ─> src/*Content.g.cs
tools/ui_text_{zh,en}.json + en_v06_part*.json ─┘                        src/ChapterScripts.g.cs
                                                                         src/ExpressionContent.g.cs
                                                                         Localization/{zh,en}.csv
                                                                              │
  (ja: tools/ja_translations.json + ja_batch_*.py -> apply_ja_translations.py -> Localization/ja.csv)
  (ko: Localization/ko.csv 直接维护)
                                                                              │
运行时：各路线 Story/Text + ChapterVisits + PostEndingDaily ── L.Get(key) ──> CSV 正文
                                                                              │
   DialogueSpeakers（名牌/历史）＋ StoryPresentation（副人物槽）＋ NarrationBox（独立旁白横幅）
   ＋ PortraitCompat / PortraitQuality（常规/高清切换）＋ PortraitExpression（逐行表情）
   ＋ EndingPageUI / StoryCgOverlay（全屏 CG / 结局页）
                                                                              │
                                      DialogUIManager 原生显示
                                                                              │
                         endAction / InterceptDismiss / OnDialogueFinished ──> 状态与章节推进
```

关键点：**`*.g.cs` 里不存正文**，只保存说话人、流程结构与本地化 key；运行时全部正文通过 `L.Get(key)` 从 `Localization/{zh,en,ja,ko}.csv` 读取。

## 2. 各类文案的真源位置

| 文案类型 | 真源 | 生成物 / 备注 |
|---|---|---|
| 共同线正文 | `Content/story_v06.json` + `tools/en_v06_part*.json` | `src/StoryV06Content.g.cs` + `zh/en.csv`（`er_v06_*`） |
| 恋爱线正文与选项 | `Content/love_romance_v01..03.json` | `src/LoveContent.g.cs` + `zh/en.csv`（`er_love_*`） |
| 后宫线正文与选项 | `Content/dual_romance_v04.json` | `src/DualContent.g.cs` + `zh/en.csv`（`er_dual_*`） |
| 侍从线正文与选项 | `Content/maid_v2.json` + `Content/maid_v05.json`（仅 6 个共用入口/撤案块）+ `Content/maid_v05_en_part1.json` | `src/MaidV2Content.g.cs`、`src/MaidContent.g.cs` + `zh/en.csv`（`er_maid_v2_*`、`er_maid_*`） |
| 革命军线正文与选项 | `Content/revolution_v2.json` | `src/RevolutionV2Content.g.cs` + `zh/en.csv`（`er_rev_v2_*`） |
| 结局后日常（恋爱/侍从/革命军各 4 场） | `Content/post_ending_daily_v1.json` | `src/PostEndingDailyContent.g.cs` + `zh/en.csv`（`er_postdaily_*`）；后宫循环日常在 `dual_romance_v04.json`（`dr_daily_*`） |
| 24 场独立 CG 章节（含窗口前场、图注、CG 后对白与选择） | `Content/CG章节/E*.md` + `Content/cg_chapters_en.json` | `src/ChapterScripts.g.cs` + `zh/en.csv`（`er_cgchap_*`） |
| 表情映射 | 各 Content JSON 的 `expr` 字段 + `Content/cg_expressions_v1.json` | `src/ExpressionContent.g.cs` |
| 共同线选项/通知/结局页/名字/配置说明 | `tools/ui_text_zh.json` + `tools/ui_text_en.json` | `zh/en.csv`（`er_ending_*`、`er_cg_*`、`er_notice_*`、`er_config_*`、`er_name_*` 等） |
| 物品/商业/王尔德/分红/拾荒 UI | `Content/*_ui.json`（`maid_ui`、`business_ui`、`dividend_ui`、`scav_ui`、`project_discount_ui`、`interaction_ui`、`relationship_choice_ui`、`dual_ui`、`love_ui`、`revolution_ui`） | `zh/en.csv` |
| 日语 / 韩语 | 日语：`tools/ja_translations.json` + `tools/ja_batch_*.py`；韩语：`Localization/ko.csv` | 四语全部对齐 **3,693 键** |

> 注：旧 v1 侍从线与旧 v1 革命军线的独立剧情源码已于 1.33/1.37 退役清理；`Content/revolution_v1.json` 仅作历史索引供 `tools/render_current_reading.py` 引用，不再参与 `build_content.py` 构建。

## 3. 各路线怎么把内容变成对白

| 路线 / 模块 | 构造器与调度 | 流程/选项来源 | 断点续读 |
|---|---|---|---|
| 共同线 | `StoryEngine` + `StoryV06Content` | `src/EleanorStory.cs`（第 1–24 章、失败分支、后日谈与原版保释桥接 `VanillaEleanorBridge.cs`） | 无（重进按章重播） |
| 恋爱线 | `LoveText` + `LoveContent` | `src/LoveStory.cs` / `src/LoveDirector.cs` / `src/LoveA2Closing.cs` / `src/LoveWaterShortage.cs` | 有 `cursor.<block>`（读档不匹配时自动清游标） |
| 后宫线 | `DualText` + `DualContent` | `src/DualStory.cs` / `src/DualV2Story.cs` / `src/DualDirector.cs` / `src/DualClosingDay.cs` | 有 `cursor.<block>` |
| 侍从线（v2） | `MaidV2Text` + `MaidV2Content` + `MaidText`（共用块） | **数据驱动**：`maid_v2.json` 的 `segments` 定义 lines/choice/trade；`MaidV2Story.cs`、`MaidProjects.cs`、`MaidGalaClosing.cs`、`MaidStory.cs` 控制进线与王尔德项目 | 场景级 |
| 革命军线（v2） | `RevolutionV2Text` + `RevolutionV2Content` | **数据驱动**：`revolution_v2.json` 的 `segments` 定义内容；`RevolutionV2Story.cs` 控制进线与状态 | 场景级 |
| CG 独立章节与终章 | `ChapterVisits.cs` + `ChapterVisitHooks.cs` + `ChapterFinales.cs` + `ChapterScripts.g.cs` | `Content/CG章节/E*.md` 驱动 24 场独立 CG 章节（营业交易、闭店普通客人入场、睡前/晨间窗口对白与 CG 后选择）；12 场内嵌主线/结局 CG | 场景级 |
| 结局后日常 | `PostEndingDaily.cs` + `PostEndingDailyContent.g.cs` | 恋爱/侍从/革命军各 4 场循环窗口来访，不推进主线 | 无 |

## 4. 运行时事实（改文案与修 bug 前必知）

1. **块前缀 ≠ 运行章号**：共同线第 5–24 章使用 `c04`–`c23`（前缀 = 章号 − 1）；`c10` 供第 10/11 章；`c19` 供第 20 章表白；第 12 章走侍从入口（`m11` / `v2_a0c2`）。
2. **独立旁白横幅（`src/NarrationBox.cs`）**：本 MOD 标记的旁白台词由独立无尾深色横幅 `er_narration_box` 承载，按双对话框中点动态定位，不借用 NPC 气泡，不影响原版或其他发声类 MOD。
3. **双角色槽位与名牌**：主角色走主 NPC 槽与主气泡，同伴走副 NPC 槽与 SEC 气泡；`DialogueSpeakers.cs` 负责在原生初始化后写入同伴名牌，避免首句回退“治安部警官”。
4. **无客人窗口对白（夜间/闭店/晨间）**：`ChapterVisits.cs` / `ChapterVisitHooks.cs` 负责启用并归还原生独白推进状态、临时移开卷帘遮罩，并在 `DialogUIManager.EndConversation` 异常中断或跨 MOD 拦截时自动清理锁与立绘。
5. **闭店 CG 入场（1.54/1.55）**：侍从线《第一场演出》、侍从第四幕晚会与恋爱线《公主抱约会》均改为生成普通顾客从街道走入，完成后正常继续关门/睡眠流程。
6. **表情与双档立绘**：`ExpressionContent.ByKey` 按台词 key 查表情标签（覆盖常规对白与 CG 窗口对白）；`eleanor2`/`eleanor3` 复用 `eleanor1` 表情族。`PortraitQuality.cs` 按「画像类型」（Auto / 低清晰度 / 高清晰度）在 288×212 常规纹理与 1470×1070 高清纹理间切换。
7. **旧档兼容（1.35–1.37）**：读档时自动将旧侍从/革命军/后宫路线版本补齐为当前版本，保留章节、物品与王尔德项目；中段存档若正文改写导致对话游标失效，自动清游标并从当前场景重播。

## 5. v1.56 内容体量与本地化键分布

本地化四语（`zh.csv`、`en.csv`、`ja.csv`、`ko.csv`）键集完全对齐，共 **3,693 键**；现行 `story_v06.json` 与 `dual_romance_v04.json` 均无死块：

| 模块 / 键前缀 | 内容源 | 场景 / 块规模 | 本地化键数 |
|---|---|---|---:|
| 共同线（`er_v06_`） | `Content/story_v06.json` | 139 块 / 690 行 | 690 |
| 恋爱线（`er_love_`） | `Content/love_romance_v01..03.json` + `love_ui.json` | 76 块 / 426 行 / 20 选项 | 473 |
| 后宫线（`er_dual_`） | `Content/dual_romance_v04.json` + `dual_ui.json` | 21 场景 / 84 块 / 531 行 / 38 选项 | 628 |
| 侍从线 v2（`er_maid_v2_`） | `Content/maid_v2.json` | 20 场景 / 97 块 / 12 选项 | 703 |
| 侍从共用与经营 UI（`er_maid_`） | `Content/maid_v05.json`（6 块 16 行）+ `*_ui.json` | 6 共用块 + 商业/王尔德 UI | 57 |
| 革命军线 v2（`er_rev_v2_`） | `Content/revolution_v2.json` + `revolution_ui.json` | 11 场景 / 60 块 / 7 选项 | 411 |
| 结局后日常（`er_postdaily_`） | `Content/post_ending_daily_v1.json` | 12 场景 / 118 行 | 118 |
| 独立 CG 章节（`er_cgchap_`） | `Content/CG章节/E*.md` + `cg_chapters_en.json` | 24 场独立 CG 章节 | 359 |
| 主线/终章 CG 与结局页（`er_cg_`、`er_ending_`） | `tools/ui_text_{zh,en}.json` | 4 结局页 + 终章窗口对白/图注 | 32 |
| 系统、物品、配置、提示与人名 | `tools/ui_text_{zh,en}.json` + `Content/*_ui.json` | — | 222 |
| **合计** | — | — | **3,693** |

## 6. 共同线章节→块（源码核对）

| 运行章 | 创建方法 | 块 |
|---:|---|---|
| 1 | `CreateFoodChapter` | `c01.n001–n005`, `b003–b006` |
| 2 | `CreateHouseholdChapter` | `c02.n001–n002`, `b003–b006` |
| 3 | `CreateBelongingsChapter` | `c03.n001–n005`, `b003–b006` |
| 4 | `CreateUncleChapter` | `c04.n001–n004`（1.48 重做箱子放置与举报流程） |
| 5 | 原生保释/获释桥接 | `c05.b007/b009/b010` 由桥接追加 |
| 6 | `CreateHardshipChapter` | `c05.n001–n005`, `b004`, `b006` |
| 7 | `CreateScavengerChapter` | `c06.b101`, `b003–b006` |
| 8 | `CreateScavengerSecondChapter` | `c07.b101`, `b003–b007`, `b106` |
| 9 | `CreateGiftChapter` | `c08.b101–b104` |
| 10 | `CreateLydiaChapter` | `c09.n101–n106` |
| 11 | `CreateLydiaResponseChapter` | `c09/c10` prelude 块（按 `DPreludeStep` 分支） |
| 12 | `MaidStory.CreateEntry` | `c11.b001` / `m11_b*`（侍从入口） |
| 13–17 | `CreateDrive` / `Threat` / `Decision` / `Preparation` / `Reunion` | `c12`–`c16` |
| 18–20 | `CreateMother` / `AfterReunion` / `Confession` | `c17`–`c19` |
| 21–24 | `CreateCooperation` / `LydiaSecond` / `Future` / `Conclusion` | `c20`–`c23` |
| 201 / 后日谈 | `CreateRouteD` / `CreateEpilogueClient` | `rd.b001–b005`、`ep.b001–b006` |

## 7. 改动影响面

| 想改什么 | 必须动什么 | 必须重建/检查 |
|---|---|---|
| 一句剧情正文/旁白 | 对应 `Content/*.json` 中文与英文（共同线英文在 `tools/en_v06_part*.json`） | `build_content.py` → 同步日/韩 → `check_project.py` |
| 24 场独立 CG 章节正文/选项 | `Content/CG章节/E*.md` + `Content/cg_chapters_en.json` | `build_content.py` → 同步日/韩 → `check_project.py` |
| 共同线选项/通知/结局页/配置项 | `tools/ui_text_zh.json` + `tools/ui_text_en.json` | `build_content.py` → 同步日/韩 → `check_project.py` |
| 路线选项标签/分支条件 | Content JSON（v2 路线）或对应 C# Story 文件 | `build_content.py` + `dotnet build` + 离线回归 |
| 表情分配 | Content 行 `expr` 或 `Content/cg_expressions_v1.json` | `build_content.py`（含 `build_expressions.py`） |
| 立绘/高清立绘/CG 贴图 | `Textures/Items/*.png` 与 `PortraitsHD/*.png` + `index.csv` | `pack_hd_portraits.py` + 更新美术资源登记 + `scan_package.ps1` |

## 8. 阅读底稿生成器现状

- **现行**：`python tools/render_current_reading.py` → 输出 [CURRENT_TEXT_READING.md](CURRENT_TEXT_READING.md)，聚合共同线、四条主线、CG 独立章节、结局页与结局后日常。每次改动正文后重新生成，不手改该文件。
- **已退役**：`tools/legacy/render_*` 及其产物已归档到 [archive/script_docs/](archive/script_docs/)，不要运行。
