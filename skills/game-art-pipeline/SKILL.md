---
name: game-art-pipeline
description: >-
  游戏美术资产盘点、角色立绘与表情差分、事件 CG 选图、并发起稿、局部校准及独立验收。
  支持 Eleanor 项目双构图、逐人预检、匿名选稿、跨镜头连续性、限额与离线回归。
metadata:
  version: 3.0.0
---

# 游戏美术制作与验收 v3.0.0（v3.2 主 Agent 反方公诉主力 + 异构补盲 AND 门升级）

先用项目入口 sync-check 查看本机与项目差异。先确认任务属于资产检查、制作、归档还是实装。检查与盲测仅在本机完成。只做美术时保留正文。禁止代签、自动重抽、改附件或将候选写进正式目录。发布另需明确授权。

## 执行入口

识别 Eleanor Story Expand 后先读 [项目速查](references/eleanor.md)、[资产包](packs/eleanor_story_expand.json)、仓库 AGENTS.md、docs/CG_GATE.md。**仅由项目 tools/cg_gate.py 派发**。核实仓库版本、模型路由和资产包与任务相符。技能目录的 scripts 仅供测量和回归。其他项目先确定其资产来源与授权，禁止套用本包人物、目录和场景。立绘和表情工作以项目定稿角色、透明边缘、画幅和实装尺寸为准。

## 主审职责

先运行项目入口的 plan 和 chapter-check。按实际播放路径读取同章共享事实、镜头变化与作者决定。KEEP 保留，RESELECT 重选构图，NEW 新增，REDESIGN 整体重制，LOCAL_FIX 与 CALIBRATE 分别用于局部和定向校准。后两者均须限制修改范围。仅向生成器提供参考分工与简洁方向，完整的审查记录留在本地。

主审先独立核对问题是否可见、依据哪张真源、修改收益与受损风险。判 KEEP 或 HOLD 时不派发编辑。图 1 的机位、支点、比例不适用时先重选。Eleanor 新增和重制遵循仓库 Art/CG_REFERENCE_SELECTION.md。先定镜头意图，用 ref-scout 联查 R18Hub 和构图索引，补查作者图库、官方画面与画集。ref-search 只作探索。作者明确指定图时用 ref-scout --author 登记原件，跳过竞选。局部校准免选图。

主审打开原件和 16:9 预裁，比较动作支点、视线、衣装和人物比例替换后的表现力、与相邻镜的区别。库内用 ref-info 核实编号。填写 .cg-refs/review.json，记录取舍与限制。运行 ref-check，打开实际附件，逐张核对保留特征与污染源并填 inspection.json，再 lock。未查实不能签 PASS。无合适来源先重选。ref-feedback 只预览，未经授权不写库。

Eleanor 新锁定的镜头先完成[无分数初看](prompts/stage_templates.md#首稿匿名选稿)。只交付 cold/ 给初看者，填 observations.json 后通过项目入口 cold-seal 封存，再逐图填写分数、结构硬伤数和结论。首选有实证 FAIL 才可在精修前 promote 一次，禁止改写选票、追加生图或降低验收条件。终审对每个修改版本独立核对七轴变化，指定目标必须提升，其他项不能退步或缺证据。按实际分支写 playback_note。原版与复评记录均保留。两处结构硬伤或双败停轮。

## 镜头生产

1. 按玩家实际看到的分支顺序读同章前后镜、作者保留与否决记录。记录服装结构及配饰、支撑物、空间、光向、表演及允许变化。先确定镜头，再配整章文案。
2. 新增用 new，重制用 redesign，保留镜头定向修改用 calibration。前两者优先选高质量商业二次元插图，核对原始来源和透视。对照作者图库、棕色尘埃2、R18Hub、画集，按动作、承重、视线、构图查找，排除题字、遮挡或主体数量不合的图。纯姿态模型仅作补充。作者已指定图 1 则以其为准。重制使用现役图作对照，禁止用作图 1。局部校准以现役图作底图，明确目标和可改区域。
3. 逐人检查图 1、定稿立绘或统一表情、全身服装和环境真源。确认成年身份，提示省略具体岁数与外表年龄。表情锚定骨相，表演由剧情决定。各路线预裁 16:9，独立锁定姿态。单人近景脸高目标 14%，下限 13%，双人及全身每人 9.5%。wide 仍需人脸，pov_headless 仍需人体。实测失败先检查定位和取景。刻意倾斜记录理由。`ref-check` 与 `lock` 同步执行 Layer-0 发前提示词、角色色板与切片体检（拦截脸龄词/写实词/高密度负向词、**角色发色/肤色漂移冲突词 `CHAR_COLOR_CONTRADICTION`、漏写角色权威发色锚词 `CHAR_HAIR_ANCHOR_MISSING`、以及顶部过紧裁掉标志刘海的 `IDENTITY_TRIM_CHOPS_CROWN`**；预警宽幅服装切片 `SWATCH_ARM_MAGNET_WARN`、多人立绘亮度不对称 `FACE_MASTER_ASYMMETRY_WARN`、漏写肤色/标志发型锚词与非必要 `hunyuan` 降质）；可选 `garment_state`（`intact`/`match_ref`/`pulled_down_covered`）、`body_master` 双锚与 `scene_mode: replace_bg` 空镜真源；严禁对 `hunyuan` 成图做二次 `hunyuan` 套娃（`HUNYUAN_RECURSION_BLOCKED`）。
4. 按 [选稿及终审](prompts/stage_templates.md) 经 lock、preview、dispatch。普通双路 OpenAI 与 Grok 1K，特殊组合提前选 Seedream 5.5 与 Grok 1K，按 `openrouter-image-gen` 运行；需高尺度无审查日系插画、Precise Reference（`character + style`）或分角色 `char_captions` 防串色路线时，按配套 `novelai-image-gen` 运行（改用官方 V5 Hybrid 混合提示词，严禁直接发送 OpenRouter 的 `Image 1 / Image 2` 长文）。OpenRouter 路线每路 3–4 张聚焦参考，80–300 词英文正向提示，复杂镜头分构图、表演、衣饰、场景写明细节，一次完成场景。可用不同图 1，身份服装真源一致。局部校准单次内置编辑。请求先占 `IN_FLIGHT` 账本，损坏报 `CORRUPT_LEDGER` 停机不重置；失败或停轮自动落盘 `cg-gate/FAILURE_DIAGNOSIS.md`，单独统计有效出图，禁止静默重试。
5. 先逐张独看，封存后再匿名横比。分数用于排序，不能抵消失败或存疑。重制按身份、表情、构图、服饰、空间、画风六项核对现役，至少一项提升且其余不退步。仅胜稿按需做一次 Grok 画风校准和一次 OpenAI 安全方块局修，合并前检查放大图。始终对照该路线原始姿态。每条候选路线最多 3 次请求，含起稿。每个任务最多两轮，共 6 次请求。双败、仅持平的重制或两处结构硬伤停止该轮。换图从头预检，不换任务号规避预算。改动共享真源或重排章节前可用 `asset-impact` 查全项目受影响事件。
6. [复核](references/review.md) 要求独立审阅、五项技术与审美门禁（表单内嵌 G1–G5 规范并区分硬伤与 `soft_notes` 软观察，最多 2 条软观察不阻断 PASS）、单独身份及表演否决、连续性证据、离线视觉探针（黑边 `FRAME_LETTERBOX_BARS`、双人串脸 `ID_FACE_CROSS_BLEED`、**全角色跨同章兄弟 CG 发色/肤色 CIE Lab 对比与 `audit_A` 顶部零缝隙紧贴对比色条**、大手比例与全画幅 `PARTNER LIMB CHECK`）及五项完整像素测量。像素 4/5 双审逐项解释，3/5 及以下追加母图与同级对照。近景必须事先声明。弱匹配、画外支撑人物及遮挡按 pose_review 双审举证，歧义未解决不放行。**v3.2.0 对抗式权责归位（主 Agent 反方公诉为主力 ∧ 异构/盲测/L1 正交补盲 AND 门）**：严格对齐 `game-dialogue-pipeline` 铁律 1，严禁把对抗判断外包给异构模型（外部模型只看主 Agent 递交的上下文，极易被错误文字锚词诱导）。① **第一主力：主 Agent 强制切换【反方公诉模式】**——发图前先反打自己的底图基因污染（图 1 额头宽窄/发质卷度/脸型年龄感是否与角色真源冲突）并对照真实立绘与兄弟 CG 逐词核对锚词；出图后第一时间跑 `$0` `cg_adversarial_qa.py --prosecutor-only` 生成 **1:1 等头高四图公诉板（立绘 | 兄弟1 | 兄弟2 | 候选）+ 零缝隙色条 + `prosecutor_indictment.json`**，主 Agent 在调用任何外部 QA 前必须按有罪推定逐条起诉 5 项（1.额头宽窄与眉心垂缕刘海、2.发束粗细与发质剪影、3.上庭/下颌/眼型年龄感、4.跨镜发色/线稿粗细/衣饰剪裁、5.多项边缘偏移叠加一票否决 `Compound Drift Veto`），任一确凿硬伤或 `≥2` 项边缘偏移叠加即内部直接打回，绝不替自己找借口、也不浪费外部 QA；② **第二层正交补盲（Layer-2，`cg_gate.py <dir> adversarial-qa <cand>`）**——仅在主 Agent 自诉通关后启用，**仅使用作者明确授权的第三方 Claude 接口（`ART_QA_*` / `MACRO_QA_*` / `--api-key-file`，走 Anthropic 原生 `/v1/messages` 多模态协议，默认 `claude-sonnet-5-6`，严禁静默回退 OpenRouter 或未授权模型）**，**反自我欺骗锁定**：文本卡中剥离我方主观发/脸形容词，强迫其直接肉眼比对图 2 1:1 等头高真图与图 1 三联，按 `adversarial_art_qa_v1.md` v1.2（含多项偏移叠加 `REJECT` 硬规）独立判 6 红灯补足主 Agent 盲区，命中关键红灯由 Python 代码强制 `REJECT` 并锁死 `verify`。**双向否决 AND 门**：主 Agent 反方公诉否决 → 打回（外部 PASS 不可覆盖）；外部/盲测否决 → 打回（主 Agent 不可覆盖）。实证边界：垂坠裙装下臀腿 3D 解剖与房间透视属跨家族 VLM 共同盲区，仍须由 DWPose + 黑白剪影 X-Ray + 人工终审兜底。**两段式托管闭环**：作者拍板立项方向后，主 Agent 在单槽 ≤2 轮 / 6 次生图硬顶内自主执行「反方选图核查→L0→起稿→主 Agent `$0` 反方公诉（先过自己这关）→L1 量化→独立盲测 ∧ 授权 Claude 5.6 补盲→按病因自动修正」，**仅在 AND 门全部通关后才呈交三联终稿请作者验收**（或触顶熔断附 `FAILURE_DIAGNOSIS.md` 升级决策）。作者预览用 author-preview。遇校准退步可用 reassess 复评已选原稿，保留初选和停轮记录。正式交付须通过 verify。作者决定、归档、实装分别记录。统计首稿、成组可用率、调用、作者否决率与自动异常预警，分清历史回放与真实生产。

## 审阅与生成隔离

借鉴对白管线的分工。镜头事实只进审阅材料，不向生成提示追加审计清单。独立观察、同组择优、编辑后复核分开记录。对照局部编辑前后的人脸和细节，逐项填写 protected_regions。保护区差异只定位变化，不能自动判优劣。相同任务二轮重复发送已出图的相同首稿请求时停止，优先查构图与输入。详见[项目操作](../../docs/CG_GATE.md#无分数初看)。

## 离线验证

从技能目录运行以下命令（含一键真实环境离线自检与表面哈希锁校验）。两套技能共用项目内 Art/pipeline-calibration-v1/frozen-292 的只读图像。安装时连同仓库资源保留。运行标识不可复用。

```powershell
python -B scripts/probe_art_pipeline.py --offline
python -B scripts/art_surface_lock.py --verify-lock
python -B scripts/benchmark.py --check
python -B scripts/build_calibration_bench.py --tag dev_run01
python -B scripts/build_holdout_bench.py --tag holdout_run01
python -B scripts/benchmark.py --tag jacket_run01
```

只向评审交付各轮 blind 子目录和必要角色/任务资料。填完 review.json 后由协调者执行 python -B scripts/benchmark.py --score <本轮目录>。保存独立结果，禁止把标签、历史分数或 private-key.json 发给评审。修改评审口径时分别比较合格放行和问题拦截，禁止按留出集逐例调词。历史题已用于研究时须另备未见样本再报告泛化率。只重建图板不视为完成盲审。

## 配套图像后端技能索引

此索引仅说明跨项目能力。Eleanor 项目以仓库 cg_gate.py 和锁定资产包为准，未注册后端不得派发。

- **OpenRouter 后端**：`openrouter-image-gen`（`~/.agents/skills/openrouter-image-gen/SKILL.md`）——承接 OpenAI / Seedream 5.5 / Grok 2.0 / 混元 v3.5 多参考图编辑与探路。
- **NovelAI 原生后端**：`novelai-image-gen`（`~/.agents/skills/novelai-image-gen/SKILL.md`）——承接 NovelAI V5 / V4.5 原生生图、Precise Reference（`character` + `style` 拆槽锁定）、`char_captions` 分角色防串色、`source#/target#` 交互、`::` 正负数值加权与 `audit_nai_prompt.py` 零费用预检；与 OpenRouter 提示词体系严格隔离。
