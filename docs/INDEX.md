# 文档索引与权威性说明

最后整理：2027-01-02（[1.74 发布后](archive/releases/RELEASE_1.74.md)）。本文件是 `docs/` 的总入口：说明每类文档的用途、权威性和维护义务。新增、移动或归档文档时，同步更新本文件与 [archive/README.md](archive/README.md)。

> **线上工坊标题与简介由作者维护；工坊更新说明可由 Agent 随发布创建并提交。** 本仓库里的 `NEXUS_README.txt` 与 `archive/workshop/` 只是本地打包输入或历史记录，不是线上状态的权威副本；不要拿本地记录去推断线上现状。

## 1. 真相源链（先看这里）

| 内容 | 唯一真源 | 派生/证据 | 不要手改 |
|---|---|---|---|
| 剧情正文与选项 | `Content/*.json`（共同线、恋爱三卷、后宫、侍从共用/v2、革命军 v2、结局后日常） | `src/*Content.g.cs`、`Localization/zh.csv` | 生成物 |
| CG 独立章节（25 场） | `Content/CG章节/E*.md` + `Content/cg_chapters_en.json` + 仓库根 `CG规划.xlsx` | `src/ChapterScripts.g.cs`、`Localization/{zh,en}.csv` | 生成物 |
| 英文 | `Content/*.json` 内 `en` 字段、`Content/cg_chapters_en.json`、`tools/en_v06_part*.json`、`tools/ui_text_en.json` | `Localization/en.csv` | 生成物 |
| 日语 | `tools/ja_translations.json` + `tools/ja_batch_*.py` 覆盖层 | `Localization/ja.csv`（由 `tools/apply_ja_translations.py` 生成） | 生成物 |
| 韩语 | `Localization/ko.csv`（直接维护，与简中/英/日 4,813 键对齐） | 无生成脚本 | — |
| 路线/结局/节点（预览页） | [route_map.html](route_map.html) 的 `DATA`/`CHART`（仅作者要求时维护，可落后于实现） | [ROUTE_MAP_MAINTENANCE.md](ROUTE_MAP_MAINTENANCE.md) 日志 | — |
| 规则与创作原则 | [PROJECT_PRINCIPLES.md](PROJECT_PRINCIPLES.md)、[COLLABORATION_PROTOCOL.md](COLLABORATION_PROTOCOL.md)、仓库根 `CLAUDE.md` | 各设计文档引用 | — |
| 发布证据 | `dist/`（不入库）+ [archive/releases/](archive/releases/)（0.67–1.74） | — | — |
| 运行美术资源 | `Textures/Items/`（148 张 PNG）+ `PortraitsHD/`（81 张高清源图与 `index.csv`）+ [当前正式美术变更](../Art/approved-assets-2026-12-13/README.md) + [1.61 发布基线](../Art/runtime-audit-1.61-2026-12-12/inventory.json) | `Art/` 存母版与交付记录，打包时由 `tools/pack_hd_portraits.py` 导出无损差分 | `preview.png` 单列为发布封面，候选不进入运行区 |

阅读材料：当前正文阅读底稿是 [CURRENT_TEXT_READING.md](CURRENT_TEXT_READING.md)（由 `tools/render_current_reading.py` 从 `Content/` 生成，块级）；更早的旧阅读稿已归档到 [archive/script_docs/](archive/script_docs/)。

## 2. 现行权威：规则与创作基准

改动正文、剧情、设计、美术方向或发布文案前必读。

| 文档 | 用途 | 变更义务 |
|---|---|---|
| [PROJECT_PRINCIPLES.md](PROJECT_PRINCIPLES.md) | 项目定位、创作原则、检查表 | 作者决定；Agent 不得自行增删原则 |
| [COLLABORATION_PROTOCOL.md](COLLABORATION_PROTOCOL.md) | 删除、纠错与全范围核查协作规则 | 多步修改/审查前必读 |
| 仓库根 `CLAUDE.md` | 工程与内容工作规则、发布纪律 | 规则变化时同步 |
| [新章对白写作指引.md](新章对白写作指引.md) | 新章起草与监修，处理说明腔、机械断句、动作挤框与分支复述 | 写本次来访和选项时使用，按前后文顺读 |
| [原作Eleanor章节_对照稿_2026-11-10.md](原作Eleanor章节_对照稿_2026-11-10.md)、[原作非台词表现与MOD应用审计_2026-11-10.md](原作非台词表现与MOD应用审计_2026-11-10.md) | **作者的主要文风/表现参照**：游戏本体官方中文与原生表现 | 只作参照；不把原作文本当 MOD 事实 |
| [埃利诺-角色设定.txt](埃利诺-角色设定.txt)、[莉迪亚-角色设定.txt](莉迪亚-角色设定.txt)、[索菲娅-角色设定.txt](索菲娅-角色设定.txt) | 三位角色的**一级人设**（冻结只读）：共同线状态下的基准人设 | 除作者明确要求外不修改 |
| [埃莉诺与莉迪亚_全局人设基准_2026-11-11.md](埃莉诺与莉迪亚_全局人设基准_2026-11-11.md) | 各路线/阶段表的参考材料；冲突时以一级静态卡与 Content 为准 | 关系或阶段行为变化时同步 |
| [文风与玩家台词基准_2026-11-10.md](文风与玩家台词基准_2026-11-10.md) | **参考**：根据原作与预设整理的写作分析，不是作者提供的标准 | 与游戏原文冲突时以原文与静态卡为准 |
| [ROUTE_MAP_MAINTENANCE.md](ROUTE_MAP_MAINTENANCE.md) + [route_map.html](route_map.html) | 路线图、结局编号、发布时间线 | 仅作者主动要求维护时同步并跑 `tools/check_route_map.py`；默认不随剧情改动或发布更新 |
| [MODDING_SECURITY_COMPATIBILITY.md](MODDING_SECURITY_COMPATIBILITY.md) | MOD API 安全边界、正式版/测试版兼容与发布前检查清单 | 发布前按该文件清单核对 |
| [TESTING_CONSOLE.md](TESTING_CONSOLE.md) | F8/F9 调试面板按钮与测试流程（已对齐 v1.56 `DebugTools.cs`） | 调试按钮变化时同步 |

## 3. 剧情、文本与运行调用

| 文档 | 状态 | 说明 |
|---|---|---|
| `Content/*.json` 与 `Content/CG章节/E*.md` | 现行 | 正文与 CG 章节真源；见 §1 |
| [侍从线_主从典身重构规划_2026-12-28.md](侍从线_主从典身重构规划_2026-12-28.md) | **现行设计基准（2026-12-28）** | 侍从线「典身立契→护短与重金造货→变现关头还自由→自愿押回喊主人」五段弧光与逐章分工 |
| [革命军线_去树洞原版对齐重构规划_2026-12-29.md](革命军线_去树洞原版对齐重构规划_2026-12-29.md) | **现行设计基准（2026-12-29）** | 革命军线 11 章去树洞化与原版对齐重构：店主以看货、验枪、算账、担险与暗号参与，保留 7 场锁定 CG/夜戏 |
| [RUNTIME_TEXT_MAP.md](RUNTIME_TEXT_MAP.md) | **现行工作参考（v1.56）** | 源码核对的正文/CG 章节/结局后日常调用链、键分布与改动影响面 |
| [CURRENT_TEXT_READING.md](CURRENT_TEXT_READING.md) | **当前阅读底稿（v1.59）** | 由 `tools/render_current_reading.py` 从 `Content/` 生成；改内容后重建，不手改 |
| [TEXT_STYLE_AUDIT_STANDARD.md](TEXT_STYLE_AUDIT_STANDARD.md) | 专项审计参考 | 记录 AI 感成因假设及盲测方法；日常写作优先用 [新章对白写作指引.md](新章对白写作指引.md) |
| [archive/script_docs/后宫收束_手动改写工作稿_2026-11-15.md](archive/script_docs/后宫收束_手动改写工作稿_2026-11-15.md) | 作者手稿（已归档，原样保留） | `dv12`/`dv13` 作者原始改写底稿；禁止覆写 |

原作研究参考（非 MOD 事实）：[原作经营机制盘点与Eleanor路线组合研究_2026-11-09.md](原作经营机制盘点与Eleanor路线组合研究_2026-11-09.md)、[NATIVE_STORY_MECHANISMS_ASSESSMENT.md](NATIVE_STORY_MECHANISMS_ASSESSMENT.md)。

## 4. 美术、CG 与生图管线

### 4.1 现行资产与总体规范

| 文档 | 状态/用途 |
|---|---|
| [Art/README.md](../Art/README.md)、[Art/ART_REQUIREMENTS.md](../Art/ART_REQUIREMENTS.md)、[Art/PROMPT_TEMPLATES.md](../Art/PROMPT_TEMPLATES.md)、[Art/SCENE_CG_STYLE.md](../Art/SCENE_CG_STYLE.md) | 现行立绘/表情（288×212 常规 + 1470×1070 高清）、提示词模板与非结局 CG 规范 |
| [CG_CURRENT_PLAN.md](CG_CURRENT_PLAN.md) | 现行 CG 排期与实装对照表（4 条路线 38 个场景、64 格，已全部以 960×540 实装） |
| [CG_LOCATION_AND_PLACEMENT_PLAN.md](CG_LOCATION_AND_PLACEMENT_PLAN.md) | 地点、站位、服装、投放类别与 brief 字段（强制约束） |
| [CG_CANDIDATES_BY_ROUTE.md](CG_CANDIDATES_BY_ROUTE.md) | 36 格候选扩张池（非当前排期，用于后续增量参考） |
| [LONG_EVENT_CG_HOOKS.md](LONG_EVENT_CG_HOOKS.md) | 长对白事件的动作/交易断点与中场 CG 挂点 |
| [1.61 接管报告](../Art/runtime-audit-1.61-2026-12-12/README.md) · [逐图审阅台](../Art/runtime-audit-1.61-2026-12-12/index.html) · [文件登记](../Art/runtime-audit-1.61-2026-12-12/inventory.json) | 发布包校验、逐图建议、高清差分及表情调用复查。[1.56 登记](美术资源登记_1.56_2026-12-03.json)仅用于历史比较 |
| [场景参考](../Art/场景参考/SCENE_STYLE_ANALYSIS.md)与[环境接触表](../Art/environment-reference-audit-2026-11-18/README.md) | 下层区空间、场景构图、画面来源与参考用途 |

### 4.2 像素 CG 合同、导出与质量门槛

新会话从[项目 CG 接手指引](../AGENTS.md)进入，派发按 [v2.9.2 门禁](CG_GATE.md)执行。亲密事件用[美术规范的亲密场景章节](../Art/SCENE_CG_STYLE.md#亲密场景)判断尺度、构图和保留项。各轮选稿与禁改细节写入[逐镜记录](CG_PROMPT_TEMPLATE.md#逐镜记录)。

| 文档 | 用途 |
|---|---|
| [CG_STYLE_CONTRACT.md](CG_STYLE_CONTRACT.md) + [cg_style_contract.json](cg_style_contract.json) | CG Style Contract v5（各供应商母图分辨率、像素语法、内容锁与 QA 约定） |
| [CG_STYLE_REFINEMENT_WORKFLOW.md](CG_STYLE_REFINEMENT_WORKFLOW.md) | 新镜头起稿、整图校准、核脸、对齐环境、游戏尺寸复验和分支相册检查 |
| [CG_RUNTIME_EXPORT_STANDARD_2026-11-23.md](CG_RUNTIME_EXPORT_STANDARD_2026-11-23.md) + [CG_SIZE_CONFORMANCE_REGISTRY_2026-11-23.json](CG_SIZE_CONFORMANCE_REGISTRY_2026-11-23.json) | 960×540 运行图 Lanczos 导出标准与尺寸合规登记 |
| [CG_PROMPT_TEMPLATE.md](CG_PROMPT_TEMPLATE.md)、[PROMPT_SPEC_V2_2026-11-20.md](PROMPT_SPEC_V2_2026-11-20.md)、[OFFICIAL_PROMPT_GUIDES_2026-11-20.md](OFFICIAL_PROMPT_GUIDES_2026-11-20.md) | 现行 v5 CG 提示词模板、Prompt Spec V2 与各模型官方文档摘要 |
| [CG_PROMPT_ARCHIVE_POLICY.md](CG_PROMPT_ARCHIVE_POLICY.md) + `cg_prompt_archive/` | 已通过 CG 提示词留档规则与提示词档案 |
| [SCENE_REFERENCE_STANDARD_2026-11-23.md](SCENE_REFERENCE_STANDARD_2026-11-23.md) + [SCENE_REFERENCE_STANDARD_2026-11-23.json](SCENE_REFERENCE_STANDARD_2026-11-23.json) | 场景参考画布、颗粒与色板标准 |
| [CG_COMPOSITION_GUIDE_2026-11-20.md](CG_COMPOSITION_GUIDE_2026-11-20.md)、[CHARACTER_BODY_ANCHORS_2026-11-20.md](CHARACTER_BODY_ANCHORS_2026-11-20.md) + [character_body_anchors_2026-11-20.json](character_body_anchors_2026-11-20.json) | 构图准则与三位角色身体比例锚定 |
| [FULLBODY_OUTFIT_SWAP_PIPELINE.md](FULLBODY_OUTFIT_SWAP_PIPELINE.md)、[IMAGE_SHARPNESS_GATE.md](IMAGE_SHARPNESS_GATE.md)、[HAIR_COLOR_QA_2026-11-23.md](HAIR_COLOR_QA_2026-11-23.md) + [HAIR_COLOR_QA_2026-11-23.json](HAIR_COLOR_QA_2026-11-23.json) | 全身换装、清晰度门槛与发色量化复核 |
| [T0_ANATOMY_POLICY_2026-11-20.md](T0_ANATOMY_POLICY_2026-11-20.md)、[T0_OCCLUSION_RULES_2026-11-20.md](T0_OCCLUSION_RULES_2026-11-20.md)、[PROMPT_MINIMALISM_POLICY_2026-11-20.md](PROMPT_MINIMALISM_POLICY_2026-11-20.md)、[REGENERATION_FIRST_CORRECTION_POLICY.md](REGENERATION_FIRST_CORRECTION_POLICY.md) | 解剖 T0 验收、遮挡判定、提示词精简与重生成优先规则 |
| [IMAGE_MODEL_ROUTES_2026-11-20.md](IMAGE_MODEL_ROUTES_2026-11-20.md) + [image_model_routes_2026-11-20.json](image_model_routes_2026-11-20.json)、[GROK_LARGE_CG_ROUTING_2026-11-21.md](GROK_LARGE_CG_ROUTING_2026-11-21.md)、[GROK_PIXEL_SIZE_POLICY_2026-11-23.md](GROK_PIXEL_SIZE_POLICY_2026-11-23.md)、[GROK_STYLE_LANE_2026-11-23.md](GROK_STYLE_LANE_2026-11-23.md)、[OPENROUTER_GROK_IMAGE_PARAMS_2026-11-21.md](OPENROUTER_GROK_IMAGE_PARAMS_2026-11-21.md)、[OPENROUTER_HUNYUAN_SIZE_RULE_2026-11-23.json](OPENROUTER_HUNYUAN_SIZE_RULE_2026-11-23.json)、[OPENROUTER_IMAGES_SIZE_RULE_2026-11-23.json](OPENROUTER_IMAGES_SIZE_RULE_2026-11-23.json)、[GALLERY_METADATA_LOOKUP.md](GALLERY_METADATA_LOOKUP.md) | OpenRouter / Grok / 混元生图接口、尺寸规则与画廊元数据查询 |

**结局与 CG 事实说明**：现行五个结局为 **E1 恋爱、E2 朋友、E3 侍从、E4 后宫、E9 革命军**。四条路线完成结局 **E1/E3/E4/E9** 各配独立结局页与结局 CG（连同事件 CG 共 64 张，全部以 960×540 像素规范实装）；E2 朋友结局沿用原生 GameOver，不配 MOD 页面/CG。

## 5. 本地化与发布

| 文档/路径 | 用途 |
|---|---|
| [JA_LOCALIZATION_STYLE.md](JA_LOCALIZATION_STYLE.md)、[KO_LOCALIZATION_STYLE.md](KO_LOCALIZATION_STYLE.md) | 日语/韩语本地化风格规则；当前四语（ZH/EN/JA/KO）均对齐为 4,813 键 |
| [NEXUS_README.txt](NEXUS_README.txt) | Nexus 打包输入（当前已同步至 1.58；线上页面文案仍以作者手动同步为准） |
| [PROJECT_HISTORY.md](PROJECT_HISTORY.md) | 项目制作过程、0.1–1.59 版本脉络、生产方式与文档演变 |
| `docs/archive/workshop/` | 旧工坊/Nexus 简介与更新说明历史记录（0.61–1.23；非权威） |
| `docs/WORKSHOP_CHANGELOG_<version>.txt` | 本地工坊更新说明源文件（当前保留 1.24–1.34、1.59、1.61–1.74 双语记录；发布时用 `-NotesFile` 传入，旧版移入 `archive/workshop/`） |
| `docs/archive/releases/` | 0.67–1.74 全部 108 份发布记录（变更与验证证据） |
| `dist/` | 本地最新打包与平台回执证据（不入库） |

## 6. 写作生产管线（本地工具）

[CG 整章双稿与离线复评](../tools/cg_writer/README.md) 使用本机 game-dialogue-pipeline（现已收入 `skills/game-dialogue-pipeline/`）。当前样例是侍从线第 58 晚《兔女郎Play》，默认只组装提示词。跨章状态账本在 [story_state_facts.json](story_state_facts.json)，由 `tools/check_project.py` 校验并与 `Content/` 场景 ID 对齐；2026-12-30 的管线复盘、维护清单与迭代建议见 [AI文案管线压测复盘](AI文案管线压测复盘_2026-12-30.md)、[AI文案管线维护清单](AI文案管线维护清单_2026-12-30.md)、[AI文案管线 v8.2.2 迭代建议](AI文案管线_v8.2.2_问题与迭代建议_2026-12-30.md)。

`tools/NovelWorkFlow_Eleanor/` 是曾用于生成候选正文的实验管线（不入库）。它未接入游戏构建；自 2026-11-17 起正式修订直接在 `Content/*.json` 与 `Content/CG章节/` 上完成。若调用该管线，仍须严格遵守 `CLAUDE.md` 的「Writer pipeline usage rules」（只加载三文件、默认只改 world book、修改 `writer_prompt_template.md` 需作者批准、`writer_system_prompt.md` 只读）。历史评估记录见 [archive/text/](archive/text/)。

## 7. 维护规则

1. 正文改动：`Content/*.json` / `Content/CG章节/E*.md` → `python tools/build_content.py` → `python tools/check_project.py`；不手改 `.g.cs` 或 `zh.csv`/`en.csv`。
2. 路线图：仅作者主动要求时维护 [route_map.html](route_map.html) 与 [ROUTE_MAP_MAINTENANCE.md](ROUTE_MAP_MAINTENANCE.md)，维护时跑 `python tools/check_route_map.py`；默认不随剧情改动或发布更新。
3. 发布：递增 `manifest.xml` 版本 + 同步 `README.md` 版本节；发布记录放入 [archive/releases/](archive/releases/)。创意工坊更新说明可由 Agent 随发布创建、编辑和提交（源文件 `docs/WORKSHOP_CHANGELOG_<版本>.txt`，用 `-NotesFile` 传入；旧版移入 `archive/workshop/`）；工坊标题与简介仍由作者控制。
4. 文档整理：现行规范与参考放 `docs/` 根；被取代的设计、已完成审计、一次性实验与发布记录归入 `docs/archive/<类别>/`，同步更新本文件与 [archive/README.md](archive/README.md)。
5. 实机验收：Agent 只负责离线检查、Release 编译、原生扫描与打包证据；实机验证由作者决定与执行。
6. Git 提交与推送：必须由作者明确指令，Agent 不自动提交或推送（GitHub / Steam 工坊 / Nexus 同理）。
7. 不确定权威性时：先看本文件 §1/§2；历史文档与 `docs/archive/` 中保留的旧称呼和旧口径不作为当前实现依据。
