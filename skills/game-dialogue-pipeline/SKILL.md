---
name: game-dialogue-pipeline
description: >-
  中文游戏脚本、角色窗口对白与全屏亲密/多图 CG 剧场的抗 AI 味生产全管线（v8.2.6：主 Agent 编排裁决与实机制片把关 +
  四道防退化硬锁与金丝雀门 + 跨章状态事实表 + 上游 Claude 总架构师（支持 brief-batch）+ Layer-0 终态载荷硬门禁 +
  中游 Argon 冻结双轨主笔与 ≤3 轮 6 抽硬熔断 + 非 R18 对话 CG 原生单轮双轨 dual-dialogue + 下游三层正交质检、多图发前预检、盲多模态对抗终审与主 Agent 全上下文对抗终审 Layer-3B + 定点手术闭环）。
  用于存量路线重构、规划新线节拍、起草或重写游戏剧情/调情/亲密对白、消除宏观与微观 AI 味、拦截跨章与图文穿帮、或迁移到新电脑。
metadata:
  version: 8.2.6
  updated: "2027-01-02"
  scope: 架构师与第2层QA跨项目零耦合；主笔底座与冻结P4默认面向《深空当铺》标定，跨项目可按 --system-prompt / --character-card 替换
---

# 中文游戏脚本抗 AI 生产全管线（v8.2.6）

以 **主 Agent（Orchestrator）** 为核心大脑的团队协作生产管线：**主 Agent 编排裁决 → 上游架构师（Architect）→ 发前提示词门禁（Layer-0）→ 真双轨异构竞稿主笔（Writer）→ 三层正交质检（Layer-1/2/3）**。

## 团队分工与路由表

| 阶段 / 岗位 | 入口脚本 | 系统提示词 / 范本 | 核心职责 |
|---|---|---|---|
| **编排裁决（主 Agent）** | 本 `SKILL.md` | — | 动态装配项目世界书、调度外脑、执行 4 项强制反方核查并最终裁决采纳/否决 |
| **上游架构师** | `run_architect.py --task review\|blueprint\|refactor\|brief\|brief-batch` | `prompts/architect_system_prompt_v1.md`（v1.3） | 抓宏观病灶、存量 `KEEP/TWEAK/REWRITE` 重构、单次 `brief-batch` 批量产出 160–240 字纯戏核 Brief 并联动 L0 lint |
| **Layer-0 发前门禁（\$0）** | `eval_prompt_gate.py`（v1.3 · 终态载荷全量硬审） | 冻结规则 + `P4` | 发前审最终非范本总载荷：**`wb+brief ≤ 520` 汉字、`禁令词 ≤ 5`、零代码泄漏、窗口上限 `≥19` 行、0 硬红线 + `PromptScore ≥ 0.75`**，未过退出码 `5` |
| **中游主笔（窗口 · 默认双轨）** | `run_writer.py --mode window --route <路线>` | **D1** `window_steady_v81.md`（`@0.85`）× **D2** `window_coldcut_v81.md`（`@1.0`）+ `--fewshot heroine\|senior_friend` | **真异构双轨竞稿**：D1 正向拧巴稳态 + 一口气一条气泡；D2 省寒暄冷切入 + 反 Top-1 套话 + 自由切口；强制日志记录 `lane/temp/Jaccard` |
| **中游主笔（下层 NPC）** | `run_writer.py --mode window --route <路线> --system-prompt ...npc_v1.md --fewshot npc_vanilla` | `writer_system_prompt_window_npc_v1.md` + `human_fewshot_pack_npc_vanilla_v1.md` | 革命军/黑市/下层硬派客串场（默认同样走 D1 `@0.85` × D2 冷切 `@1.0`） |
| **中游主笔（亲密 CG · 默认双轨）** | `run_writer.py --mode cg-theatre --route <路线>` | **D1** `cg_steady_v81.md`（`@0.85`）× **D2** `cg_coldcut_v81.md`（`@1.0`）+ `heroine`（或 `--fewshot cg_indoor`） | 锁定高分双轨底座 + 精简 Brief（≤235 字、零装饰物/零静态姿势）、默认纯线性、不写 `**切图**` |
| **中游主笔（非 R18 多图 CG · 原生双轨）** | `run_writer.py --mode cg-theatre --preset-mode dual-dialogue --draws 2` | **D1** `cg_dialogue_steady_v1.md`（`@0.85`）× **D2** `cg_dialogue_coldcut_v1.md`（`@1.0`）+ `heroine` | 非床戏/前期暧昧多图 CG：单轮 2 抽共用 1 轮预算与跨轨 Jaccard、去喘息/`♥`、零静态 alt-text |
| **Layer-1 冻结机检（\$0）** | `eval_p5.py`（内置于 `run_writer.py`） | `resources/p4_frozen_v3.json` | `P4_dlg` 主导（`0.35 / 0.45 / 0.55`）+ `Axis2 ≥ 0.50` + 零红线 + `brief_echo` & `cross_lane_jaccard` 审计 |
| **Layer-2 独立严审 QA（原生支持多模态）** | `eval_macro_qa.py`（或 `--macro-qa` 传 `--cg-image` + `--intro-file`） | `prompts/qa_macro_v2.md` + 客观角色卡（`--character-card`）+ 状态事实表（`--state-facts`）+ 真实 CG 原图与前场原文 | **严禁喂主笔 Brief**；窗口场走纯文本 6 红灯，多图 CG 场原生接入 `--cg-image` 与 `--intro-file` 一次审清逻辑/前场/真实图面/POV/alt-text，零尺度审查，代码硬裁决 |
| **多图盲多模态对抗终审（Layer-3A）** | 独立只读多模态子 Agent（仅多图 CG 场） | `prompts/adversarial_multimodal_critic_v1.md` | 盲分数、盲 Brief，直接对照真实 CG 原图 + 完整前场原文 + 创作原则抓硬伤；硬/软严格分层，单章复审硬顶 1 次 |
| **主 Agent 全上下文对抗终审（Layer-3B）** | 主 Agent 本人（所有场次必选终关） | `references/qa-and-evaluation-spec.md` 第六节（再续） | 异构 L2/L3 均 `PASS` 后必切敌对检察官视角，携完整仓库上下文查 5 项盲区（实机代码演出时序、跨章同日撞梗、分调段连读自我克隆、全仓词表与手改二次穿帮、单图离画幅度），严禁以异构盲审 `PASS` 免责 |
| **跨章状态事实表（\$0）** | `story_state_facts.py`（仅喂上游架构师与下游 L2/手术复审） | `prompts/state_facts_template.json` | 维护每场必真前情、并存分支、`allowed_speakers` 白名单与禁假设；**严禁直灌主笔 User Prompt** |
| **主笔表面锁与金丝雀** | `run_canary.py`（已挂入 `probe_writer.py --offline`） | `resources/writer_prompt_lock.json` + `examples/canary_set/` | 锁死 8 份主笔提示词/范本与 `build_draw_plan` 哈希；任何改动须过 3 场金丝雀实测才可 `--update-lock` |
| **定点手术复验闭环** | `apply_surgical_fix.py` | 冻结 `P4` + `qa_macro_v2.md` | 支持 L2 `MINOR_FIX`（或 `--allow-coldread-tweak`）以及 **L1 准过线微剪（`--allow-l1-rescue`，限 ≤2 处孤立机械小错、≤2 行、≤6% 字数变动、优先只删不加或 1–2 字微调）**；均硬锁 L1 零退化 + L2 复审翻绿 `PASS` 才放行，落盘不可变回执 |

## 七条不可动摇的铁律

1. **主 Agent 强制反方核查与实机制片把关（防外脑盲从、保作者惊喜感）**：存量调整必走 `refactor`（喂全线每章 1 句现状表，最小改动）；全新章节不把逐章审大纲推回作者，由主 Agent 在蓝图→主笔前与成稿→交付前内部完成 4 项硬核查：①代码/引擎机制现实（纯对话绝不演无实物摆货或假买卖，真交易必挂真实交易节点）、②原作器物边界与相邻原文/锁定 CG 图面、③跨日情绪阶段衔接与自然落拍（不悬空截断）、④项目原则的核心爽感与角色吸引力红线。不达标即在内部打回架构师或主笔，绝不靠向主笔堆禁令墙妥协，也不把半成品交由作者兜底。
2. **一句话方向优先 & Brief 四条减法铁律**：
   - 文风/尺度只给一句方向话；仅引擎硬契约（`≤32` 字、主角写 `店主`、窗口不进店、禁分支内 `**切图**`）写死；绝不写静态 CG 视觉清单或镜头定格姿势。
   - 重写 Brief 严守四条减法：①**只留真骨架**（机制钩子 + 跨章因果 + 关系张力），彻底剥离前任一次性装饰物（钥匙/门锁/灯具/工作台/花堆）；②**严禁虚构原作不存在的实体道具/栏目升格为多章主线骨架**；③行文冷静干练，**不口语化预嚼台词，自然落拍收尾（既不硬塞“催早点拉卷帘回家”模板，也不把终句悬空截断在提问等回话的半空）**；④`DO NOT SAY` 只写跨章边界与禁忌称呼，严禁搬运废稿残词。
3. **真双轨异构竞稿、纯线性直出与多 CG 后置插图**：
   - `run_writer.py` 默认 `--preset-mode dual`（D1 = `steady @ temp=0.85` 正向稳态主轴 × D2 = `coldcut @ temp=1.0` 异构冷切冲金），**严禁把同一预设静默抽两遍**，也严禁把 Argon 温度拉过 `1.05`（`1.15` 越过连贯性悬崖）；每轮实测并记录 `cross_lane_jaccard_4gram`（目标 `<10%`），按需可显式切 `--preset-mode steady|coldcut|legacy`。
   - 窗口与亲密 CG 彻底分调；多 CG 不分段续写（连续递进用 Mode D，高摩擦跳镜用 Mode C，定稿后用 `insert_cg_cuts.py` 纯插 `**切图**`）；常规章与 CG 章默认纯线性不加假选项，交易章单主轴直出、定稿后补 1 句极简 `**未成交**` 汇入共用段。
4. **发前硬门禁（Layer-0）+ 代码级硬止损熔断**：
   - 派发前必过 `eval_prompt_gate.py`（范本 `P4≥0.70` 且 `Ax2≥0.65`、零引号台词、**零无引号越界代写 `BRIEF_GHOSTWRITING`**、零 `clip` 诱发词、反旧稿洗稿重合 `<18%`、反文言躲雷 Goodhart、轨道与语域匹配）；
   - 单轮硬锁 `--draws 2`，取消静默连抽；同哈希拒复抽（`DUPLICATE_PROMPT_BLOCKED`）；同场满 **3 轮共 6 抽**强制 `CIRCUIT_BREAKER_HALT` 停机复盘上报，绝不盲抽；强制显式传入所属 `--route` 折；出稿后自动测 `brief_echo` 抓出跨抽复读。
5. **三层正交质检（严禁降标与混权）**：
   - **Layer-1**：`P4_dlg` 三线硬守——新稿 `0.35`（`--stage new`）、**改写默认 `0.45`（`--stage rewrite`）**、优秀 `0.55`（`PASS_GOLD`，仅限 `≥250` 字足置信）；`<30` 字拒评（绝不借全文分），`30–249` 字标 `PASS_LOW_CONF`；叠加 `Axis2 ≥ 0.50`、0 红线（含错格式未解析行 `unparsed_lines` 与截断 `truncated_output`）。`REWRITE` 不传 `--old`（改传 `--source-old` 防洗稿），纯润色传 `--old` 走 Pareto 门（须守双底线 + 显著净收益，拒 `0.001` 波动假通过）。
   - **Layer-2**：彻底隔离主笔 Brief，仅喂角色底色卡 + `--state-facts`（如有）+ `--qa-premise`；**故障闭合（Fail-Closed）**——缺项/乱码判 `QA_INVALID`、截断判 `QA_INCOMPLETE`、跳审判 `QA_PENDING`，`ship_allowed` 均为 `False`；命中红灯 1/5/6 或累计 `≥2` 项由代码强制 `REJECT`；1 项局部灯为 `MINOR_FIX`（`ship_allowed=False`，可走 `apply_surgical_fix.py` 定点手术复验闭环）；仅 6/6 完整解析且 `0/6` 放行 `PASS_ALL`。未通过时 `run_writer.py` 返回退出码 `6`；账本发前预占 `IN_FLIGHT` 且损坏时停机不重置。
   - **Layer-3**：① 常规章做 30 秒 7 项人工冷读（含 P2-01 因果三问）；② **多图 / 强视觉 CG 章（Layer-3A）**加跑 1 次无分数、无 Brief 的独立多模态盲对抗审稿（`prompts/adversarial_multimodal_critic_v1.md`，看真实 CG 原图 + 完整前场原文，硬/软严格分层，单章复审硬顶 1 次，严控批量总抽数在 **≤3 轮 6 抽**内）；③ **所有场次交稿前必经主 Agent 全上下文对抗终审（Layer-3B）**——因异构模型只拿到主 Agent 裁剪后的上下文，必由主 Agent 本人切换敌对视角直查实机代码动画时序、同路线相邻/同日章节撞梗、分调段落拼合连读自我克隆、全仓词表与手改二次逻辑矛盾及单图离画幅度；发现实锤硬伤必须定点复验或换戏核重抽，严禁拿异构盲审 `PASS` 当免责挡箭牌。
6. **最小手改 + 定点手术闭环 + 先中文后翻译**：主 Agent 仅做 `≤2` 行定点手术，优先走 **`apply_surgical_fix.py`** 强约束改动幅度、L1 零退化（`ΔP4 ≥ -0.03`）与 L2 复审翻绿 `PASS` 并留存 `SURGICAL_FIX_RECEIPT.json`；需改超 2–3 行或 `P4_dlg` 下跌 `>0.03` 一律退回主笔重抽。中文终稿拍板前不触发翻译。
7. **四道防退化硬锁与工程化进化**：① 职责硬隔离（`--state-facts` 只进架构师与 L2，绝不污染主笔 User Prompt）；② L0 终态载荷全量硬审（非范本 `≤520` 字、全载荷禁令词 `≤5`、零代码标识、窗口上限 `≥19` 行）；③ 主笔表面哈希锁 `writer_prompt_lock.json` + 3 场金丝雀门（改主笔/范本/组合器必过 `run_canary.py --run-canary --update-lock`）；④ 漂移自动预警（全抽 `delex_np < -0.20` 且 `clip=0, Ax2≥0.65` 时在 `FAILURE_DIAGNOSIS.md` 置顶报 `SUSPECTED_PROMPT_OVERCONSTRAINT`）。遇 2 抽全败/QA 连续零拦截先查提示词注水与范本，治上游不降标。

## 标准五步作业流

```bash
# 0. 环境与离线自检（零 API 消耗）
python scripts/probe_writer.py --offline
python scripts/probe_writer.py --key-check

# 1. 上游架构师（存量调整用 refactor，新线用 blueprint；经主 Agent 反方核查后展开单章 brief）
python scripts/run_architect.py --task refactor \
  --principles ./PROJECT_PRINCIPLES.md --worldbook ./world.md --route-doc ./route_1line_map.md \
  --out ./refactor_plan.md
python scripts/run_architect.py --task brief \
  --principles ./PROJECT_PRINCIPLES.md --route-doc ./route_1line_map.md \
  --blueprint ./refactor_approved.md --scene v2_a4c2 --out ./brief.md

# 2. 发前门禁 + 主笔单轮双抽 + 第 2 层独立严审（推荐挂 --state-facts 防跨章穿帮）
python scripts/run_writer.py \
  --mode window --route maid --scene-id v2_p1_settled \
  --state-facts ./story_state_facts.json \
  --brief ./brief.md --source-old ./old.txt --fewshot heroine \
  --forbidden 旧货整修栏 --draws 2 \
  --macro-qa --qa-premise "一句话客观场次前提" --out ./out_r1

# 2.5 若 L2 仅报 1 处局部红灯（MINOR_FIX），走受控定点手术复验闭环（≤2 行 + L1 零退化 + L2 翻绿 PASS）
python scripts/apply_surgical_fix.py \
  --draft ./out_r1/D1_clean.txt --qa-report ./out_r1/D1_macro_qa.txt \
  --replace "原局部穿帮句=>修正后句" --mode window --route maid \
  --state-facts ./story_state_facts.json --scene-id v2_p1_settled \
  --qa-premise "一句话客观场次前提" --out ./out_r1/fix_1

# 3. 多 CG 后置零改写插切图 / 单独复评
python scripts/insert_cg_cuts.py --in ./out_r1/D1_clean.txt --out ./out_r1/D1_cuts.txt --before "锚点句=er_event_cg_2"
python scripts/eval_p5.py --compare ./old.txt ./out_r1/D1_clean.txt --mode window --route love
python scripts/eval_macro_qa.py --file ./out_r1/D1_clean.txt --premise "一句话客观场次前提" --out ./out_r1/qa.json

# 4. 异构多模态盲审（Layer-3A，CG 章）→ 4.5 主 Agent 全上下文对抗终审（Layer-3B，必查实机时序/跨章撞梗/跨段克隆/全仓词表与手改二次穿帮）+ 30 秒冷读 → 5. 中文拍板后回写正式剧本并编译回归
```

## 参考手册索引（三册零重叠）

- **创作、Brief 与多 CG 实战手册**（Opt-2 世界书、Brief 四条减法、一句话方向、多 CG Mode D/C、去假选项与防擦边盲区）：[references/writing-and-brief-guide.md](./references/writing-and-brief-guide.md)
- **架构师、门禁与三层 QA 规范**（3×3 模块矩阵、反方核查 SOP、Layer-0 门禁、P4/P5 门禁表、QA v2.1 六红灯裁决、6 项冷读）：[references/qa-and-evaluation-spec.md](./references/qa-and-evaluation-spec.md)
- **API 运维与管线进化手册**（OpenCode Go/中转站/OpenRouter 环境变量、排错表、7 大异常红灯与 5 步工程排查标定 SOP）：[references/ops-and-diagnostics.md](./references/ops-and-diagnostics.md)
- **安装与迁移指南**：[README.md](./README.md)
