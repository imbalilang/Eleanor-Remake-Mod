# 架构师、发前门禁与三层正交质检规范（v8.2.2）

---

## 一、三角色 × 三层次模块化架构（跨项目零耦合）

| 层次 | 总架构师（Architect） | 主笔（Writer） | 宏观严审（Layer-2 QA） |
|---|---|---|---|
| **Layer-1 冻结底座** | `prompts/architect_system_prompt_v1.md`（零项目耦合） | 双轨：`*_steady_v81.md`（`@0.85`）× `*_coldcut_v81.md`（`@1.0`）；客串 `npc_v1.md` | `prompts/qa_macro_v2.md`（单篇 6 红灯严审、代码硬裁决） |
| **Layer-2 岗位调校** | 可选 `--style` 风格卡 | `window` vs `cg-theatre` + `--preset-mode dual\|steady\|coldcut\|legacy` + `--fewshot` | 可选 `--system-prompt` |
| **Layer-3 动态世界书** | `--principles` + `--worldbook` + `--route-doc` + `--state-facts` | 仅极简正向微舞台词卡（`≤350` 字、0 禁令）+ `160–240` 字纯戏核 `--brief`（**严禁把 `--state-facts` 直灌主笔**） | **与主笔 Brief 彻底隔离**：仅喂 `--character-card` + `--state-facts`（并存分支与禁假设）+ `--qa-premise` |

---

## 二、上游架构师规范与主 Agent 强制反方核查

1. **标准 5 块输入包（1,000–1,800 字）**：①项目创作原则与爽点红线、②世界观与游戏机制硬边界、③作者路线宏观走向、④已锁定前后锚点与副线进度、⑤待规划章引擎契约表（存量重构附全线每章 1 句现状表走 `--task refactor`）。
2. **机械防越权检查（`lint_architect_output`）**：自动拦截 ≥6 字引号拟写台词、说话动词引出的短拟写句、微表情摆拍词，并校验 5 字段完整性（`情绪位移 / 事件与玩法锚点 / 潜台词暗流 / DO NOT SAY / 前后衔接`）。
3. **主 Agent 4 项强制反方核查与实机制片把关 SOP**（在蓝图→主笔前与成稿→交付前由主 Agent 内部执行，**绝不把逐章审大纲推回作者**）：
   - ① 查代码与引擎机制现实（严禁把主线或伏笔锁在成交后或单分支；纯对话访客绝不演“窗内凭空摆货、估价成交入库、刷卡划账”等无实物交易，真要演买卖须走真实交易节点）；
   - ② 查原作器物边界、前后章原文与锁定 CG 图面（防伪古董/实体支付设备生造、防重句、防误删图上实画道具）；
   - ③ 查跨日情绪阶段衔接与自然落拍（同线结局后日常须接上已有亲密基线不倒退，终句不悬空截断在提问等回话半空）；
   - ④ 查项目原则与角色吸引力/爽感红线（守住阶级反差与亲密吸引力，不因反模板把情感写干；任何按 QA 修补的正文必复跑 `eval_p5.py`）。

---

## 三、Layer-0 发前提示词门禁（`eval_prompt_gate.py`，\$0）

已硬绑定进 `run_writer.py` 发请求前，未通过直接退出码 `5`（零 API 消耗），须同时满足 **0 硬红线 + 5 维综合 `PromptScore ≥ 0.75`**：
1. **范本质量底线**：`pack P4_dlg ≥ 0.70`、**`pack Ax2 ≥ 0.65`**、每段子范本 `≥ 0.55`、`0 clip`、`0 红线`（三大标准预设均已达 `P4 > 0.91, Ax2 > 0.79`）。
2. **零引号台词 & 零无引号越界代写（`BRIEF_GHOSTWRITING`）**：拦截加粗直写台词、第一人称代写口吻、多处口语转折/命令从句与冒号直出对白；同时拦截要求拆分 `未成交` 分支。
3. **零 `clip` 诱发词 & 零 AI 套词渗入正向 Brief**。
4. **反旧稿洗稿（`--source-old`）**：4-gram 重合须 `<18%`（或 `≥6` 字照搬 `<4` 处且总重合 `<25%`）。
5. **反 Goodhart 文言躲雷（`ARCHAIC_PROSE_IN_BRIEF`）**：拦截 ≥4 处半文言古风书面词。
6. **轨道与语域匹配**：白天公域禁走 `cg-theatre`；下层/革命军 NPC 须挂 `npc_vanilla`，长辈/闺蜜轻快场须挂 `senior_friend`。
7. **创作载荷长度（不含冷切轨道包装）**：Brief `50–450` 汉字（推荐 `150–300`），世界书 `≤350` 字，两者合计 `≤520` 汉字（仅统计 `wb+brief` 创作材料本身）。

> 事后闭环：`run_writer.py` 每抽自动计算 `brief_echo`（`4g_echo` + 两抽共同照抄 Brief 句段），若 `mean_echo ≥ 25%` 或跨抽共抄 `≥ 2` 句，在 `FAILURE_DIAGNOSIS.md` 置顶报 `BRIEF_GHOSTWRITING_ECHO`。

---

## 四、Layer-1 冻结双轴机检（`eval_p5.py`，\$0）

- **主轴（65% · 暗轴）**：冻结 `resources/p4_frozen_v3.json` 的 **`P4_dlg`**（去词化 4-gram 句法 + 截断罚分 `clip` + 口语连接词 + 叠词），分三条硬线：
  - **`≥ 0.55`**：优秀线（`PASS_GOLD`）；
  - **`≥ 0.45`**：改写默认线（`--stage rewrite`）；
  - **`≥ 0.35`**：全新内容入库底线（`--stage new`）。
- **辅轴（35% · 明轴）**：常规女主戏 `Axis2 ≥ 0.50`（NPC 句长 `CV`、自然短句 `≤12` 占比、逗号复句率、连逗、言情套腔/表演傲娇扣分）；下层/革命军 NPC 专轨自动松绑为 `0.0`（仅作诊断记录不硬拦），短交易铺垫也可按需传 `--min-ax2 0`。
- **零容忍硬红线**：9 类 AIbot 调情套词、单行 `>32` 字、选项 `>24` 字、括号动作、`<i>` 标签、旁白第三人称「店主/老板/玩家」、路线禁词、露骨敏感词、**格式错误未解析行 `unparsed_lines`** 与 **截断残稿 `truncated_output`**；`cg-theatre` 另拦 `~` 与明显总结腔（`不知过了多久/平日/原本端着/嗔怪/微微发颤` 等；已移除正常动作词 `彻底`）。
- **极短稿置信与静态/Pareto 门禁**：纯对白 `<30` 字拒评（`p4_dlg=None`, `REFUSED_TOO_SHORT`，绝不借全文分）；`30–249` 字标 `low_confidence=True`（最高给 `PASS_LOW_CONF`，不自动判 `PASS_GOLD`）。新稿与 `REWRITE` 传 `--source-old` 走静态线；纯润色传 `--old` 走 Pareto 门（须同时守住 `P4_dlg ≥ 0.45` + `Axis2 ≥ 0.50` + 不退化 + 显著净收益 `ΔP4≥+0.04 / Δdx≥+0.04 / ΔAx2≥+0.10` 或清除旧红线）。

---

## 五、Layer-2 独立 6 红灯严审（`eval_macro_qa.py` + `qa_macro_v2.md`）

1. **只审 6 类可举证硬伤，永不做甲乙打分**：①生造设定与世界观失焦（含虚构道具/纸笔老物件反客为主）、②物理时空与动作断层、③态度跳级与动机断裂、④说明书/常识违背/前后矛盾、⑤人设 OOC 与语态失真、⑥宏观打卡感与套路拼装 AI 味（含亲密场摘掉情趣滤镜核查高频词复读与模板收尾）；同时硬护栏**绝不因朴素粗糙与留白误杀纯人类原稿**。
2. **三层漏斗合并裁决表（代码强执行）**：

| Layer-1（`eval_p5.py`） | Layer-2（`eval_macro_qa.py`） | 合并结论 | 处理动作 |
|---|---|---|---|
| 未过 | 跳过（\$0） | `P5_BLOCKED` | 读 `FAILURE_DIAGNOSIS.md` 改 Brief/范本（受 2 抽停/6 抽熔断约束，退出码 `6`） |
| 通过 | 跳过（未传 `--macro-qa`） | `QA_PENDING` | 仅保存候选（`ship_allowed=False`），入库前必须补跑第 2 层严审与人工冷读 |
| 通过 | `QA_INVALID` / `QA_INCOMPLETE` | 同左 | 审稿回包缺项/乱码/截断（`ship_allowed=False`，退出码 `6`），调大预算或排查重审 |
| 通过 | `REJECT`（命中红灯 1/5/6 任一项或累计 ≥2 项） | `MACRO_REJECT` | **一票打回（`ship_allowed=False`，退出码 `6`）**，重构前提或 Brief 重抽 |
| 通过 | `MINOR_FIX`（仅 1 项局部红灯 2/3/4） | `MACRO_MINOR_FIX` | **默认阻断（`ship_allowed=False`，退出码 `6`）**；走 `apply_surgical_fix.py` 受控定点手术（`≤2` 行 + L1 零退化 + L2 翻绿 `PASS`）方可解锁 |
| 通过 | `PASS`（6/6 项完整解析且 0/6 红灯） | `PASS_ALL` | 双层全绿，进入 Layer-3 30 秒人工冷读确认后方可入库 |

---

## 五（续）、跨章状态事实表与 `MINOR_FIX` 定点手术闭环（v8.2.0）

1. **跨章状态事实表（`story_state_facts.py` + `--state-facts`）**：
   - 以声明式 JSON（模板见 `prompts/state_facts_template.json`）登记每条路线与每场戏的 `depends_on`、`must_be_true`、`possible_branch_states`、`forbidden_assumptions`、`active_callbacks`、`trade_contract`，并校验 DAG 无环与无悬空引用。
   - **分角色投影**：**严禁把 `--state-facts` 直灌主笔 User Prompt**（防止规则膨胀压低 P4）；给 Layer-2 QA 注入全部并存分支、纯对话/交易契约与硬禁假设，让 Claude 主动抓跨章、无实物交易与半截截断穿帮，同时保护克制留白的自然回收正例不被误杀；给 Architect 注入全线或单章连续性总览与 `allowed_speakers` 白名单。
   - 改动任一上游场景时，跑 `story_state_facts.py --file ... --impact <scene_id>` 自动列出受波及的全部下游场景。
2. **`MINOR_FIX` 受控定点手术闭环（`apply_surgical_fix.py`）**：
   - **资格硬锁**：仅接受有效 6/6 解析的 `MINOR_FIX`（仅 1 处红灯 2/3/4，0 致命红灯 1/5/6），或显式 `--allow-coldread-tweak` 的 `PASS` 稿；`REJECT / QA_INVALID / QA_INCOMPLETE / ≥2 项红灯` 一律退出码 `2` 拒修（必须退回主笔重抽）。
   - **改动上限硬锁**：默认 `changed_lines ≤ 2`（硬顶 `3`）、`cjk_change_ratio ≤ 15%`、结构标记（`**切图** / **选* / **合流** / **交易后**` 等）严格不变，超界退出码 `3`。
   - **强制双重复验**：先跑 L1 冻结 `P4/Axis2`（0 新红线、0 未解析行、`ΔP4 ≥ -0.03`、`ΔAx2 ≥ -0.05`、`Δdx ≥ -0.03`，不达标退出码 `4` 且不消耗 L2 费用），再强制复跑 L2 独立严审（含 `--state-facts`）；仅当 L2 翻绿为有效 6/6 `PASS` 才输出 `FIX_APPROVED` 与 `ship_allowed=True`，并固化 `SURGICAL_FIX_RECEIPT.json` + `SURGICAL_FIX_DIFF.patch`。`--skip-l2` 仅做离线预检，固定输出 `FIX_QA_PENDING`（`ship_allowed=False`，退出码 `5`）。

---

## 六、Layer-3 人工 30 秒冷读清单（入库前最后一道关）

1. 核对前情物件与空间边界（窗内外、道具来去、无凭空物件）；
2. 核对发色/服装不与 CG 冲突，删掉静态棒读与多余过渡解释；
3. 核对路线称呼边界（非侍从线零「主人」、长辈场零情色）；
4. 核对纯线性格式、主角写 `店主`、分支内零 `**切图**`；
5. 核对自然落拍收尾：高潮戛然而止不写行政扫尾，日常既不硬塞“催早拉卷帘”模板，也不停在向主角发问干等回话的半截截断处；
6. 摘掉色气滤镜复查高频词连环复读与前 3 句是否“背设定周报”；
7. 剧情因果三问（P2-01）：**店主的决定改变了什么？角色是否仍有自己的理由？下一次来访是否承认上一次已发生的事？**
