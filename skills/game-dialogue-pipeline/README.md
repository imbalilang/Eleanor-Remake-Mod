# 安装与迁移指南（Antigravity / Agy · v8.2.5）

`game-dialogue-pipeline/` 是一个**完全自包含、零密钥、零本机路径依赖**的 Antigravity Skill 包。拷到新电脑后按 4 步即可开箱使用。

> **跨项目移植说明**：上游总架构师（`architect_system_prompt_v1.md`）与第 2 层严审 QA（`qa_macro_v2.md`）为 **100% 跨项目零耦合底座**，通过 `--principles / --worldbook / --route-doc / --character-card` 注入任意项目即可使用（空白角色卡模板见 `prompts/qa_character_card_template.md`）；中游主笔底座与冻结 `p4_frozen_v3.json` 默认面向《深空当铺》标定，跨项目可通过 `--system-prompt` / `--fewshot` 替换。

---

## 步骤 1：放入 Agy 技能目录
- **全局安装**：复制到 `C:\Users\<用户名>\.gemini\config\skills\game-dialogue-pipeline\`（macOS/Linux：`~/.gemini/config/skills/game-dialogue-pipeline/`）
- **项目级安装**：复制到 `<目标项目>\.agents\skills\game-dialogue-pipeline\`
- 确保目标目录下直接看到 `SKILL.md`（勿多套一层同名目录）。

## 步骤 2：安装 Python 依赖（Python 3.9+）
```bash
pip install -r requirements.txt   # 仅 openai>=1.60.0, numpy>=1.24.0
```

## 步骤 3：配置 API 环境变量（绝不写死密钥）
```powershell
# 主笔推荐 · OpenCode Go（无地区限制；自动附规范 User-Agent 与 x-opencode-session）
$env:WRITER_BASE_URL = "https://opencode.ai/inference/go/openai/v1"
$env:WRITER_API_KEY = "oc_sk_..."
$env:WRITER_MODEL = "gemini-4-argon"
$env:WRITER_API_STYLE = "responses"

# 通用回退 / 按量通道 · OpenRouter（主通道遇 429/403 自动无缝切至此通道）
$env:OPENROUTER_API_KEY = "sk-or-v1-..."
$env:OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# 可选 · 架构师与第 2 层 QA 独立平价 Claude 通道
$env:MACRO_QA_BASE_URL = "https://your-claude-relay.example/v1"
$env:MACRO_QA_API_KEY = "sk-..."
$env:MACRO_QA_MODEL = "claude-opus-5-6"
$env:ARCHITECT_MODEL = "claude-opus-5-6"
```

## 步骤 4：一键验证迁移成功
```bash
python scripts/probe_writer.py --offline     # 零 API 消耗：依赖、提示词、冻结 P4、全部单测
python scripts/probe_writer.py --key-check   # 零 token 消耗：验证鉴权与 OpenCode Go 额度水位
python scripts/probe_writer.py --live-ping   # 可选：极短连通测试
```

---

## 日常命令速查

```bash
# 1. 上游架构师（存量重构 refactor / 全新规划 blueprint / 单章 brief / 批量 brief-batch）
python scripts/run_architect.py --task refactor \
  --principles ./PROJECT_PRINCIPLES.md --worldbook ./world.md --route-doc ./route_1line_map.md \
  --out ./refactor_plan.md
python scripts/run_architect.py --task brief-batch \
  --input examples/architect_input_sample.md --blueprint ./refactor_approved.md \
  --out ./briefs_batch.md

# 2. 单独跑 Layer-0 提示词自检（run_writer.py 发请求前也会自动强检）
python scripts/eval_prompt_gate.py --mode window --brief ./brief.md --fewshot heroine --source-old ./old.txt

# 3. 窗口对白真双轨竞稿（默认 --preset-mode dual: D1=steady@0.85 × D2=coldcut@1.0）+ 状态事实表 + 第 2 层独立严审
python scripts/run_writer.py \
  --mode window --route maid --scene-id v2_p1_settled \
  --state-facts ./story_state_facts.json \
  --worldbook ./wb.md --brief ./brief.md --source-old ./old.txt --fewshot heroine \
  --draws 2 --macro-qa --qa-premise "一句话客观场次前提" --out ./out_r1

# 3.5 L2 报 MINOR_FIX 或 L1 准过线微剪时的受控定点手术复验闭环（≤2 行 + L1 零退化 + L2 翻绿 PASS）
python scripts/apply_surgical_fix.py \
  --draft ./out_r1/D1_clean.txt --qa-report ./out_r1/D1_macro_qa.txt \
  --replace "原局部穿帮句=>修正后句" --mode window --route maid \
  --state-facts ./story_state_facts.json --scene-id v2_p1_settled \
  --qa-premise "一句话客观场次前提" --out ./out_r1/fix_1
# 若为 L1 ≤2 处孤立红线微剪，追加 --allow-l1-rescue（仍硬锁既有 L2 REJECT 拦截与复审翻绿）

# 3.6 校验跨章状态事实表与查看改章波及的下游场次
python scripts/story_state_facts.py --file ./story_state_facts.json --validate --impact v2_a1c5 --route maid

# 4. 多图 CG 剧场（亲密 CG 默认 dual / 非 R18 对话 CG 用 --preset-mode dual-dialogue）+ 多模态直审 + 后置零改写插切图
python scripts/run_writer.py \
  --mode cg-theatre --route love --scene-id my_cg \
  --brief examples/brief_cg_theatre_sample.md --draws 2 --macro-qa \
  --cg-image ./cg1.png --cg-image ./cg2.png --intro-file ./intro.txt \
  --qa-premise "一句话客观场次前提" --out ./out_cg_r1
python scripts/insert_cg_cuts.py --in ./out_cg_r1/D1_clean.txt --out ./out_cg_r1/D1_cuts.txt --before "锚点句=er_event_cg_2"

# 5. 单独机检 / 对比 / 第 2 层独立严审（支持原生多图 --cg-image + --intro-file）
python scripts/eval_p5.py --compare ./old.txt ./new.txt --mode window --route love
python scripts/eval_macro_qa.py --file ./new.txt --character-card examples/qa_character_card_eleanor.md --cg-image ./cg1.png --premise "一句话客观场次前提"
```

---

## 目录清单（v8.2.5）

```text
game-dialogue-pipeline/
├── SKILL.md                                     # Agy 技能入口（精炼作战手册）
├── README.md                                    # 本文件：安装迁移与命令速查
├── requirements.txt                             # 轻量依赖（openai, numpy）
├── prompts/
│   ├── architect_system_prompt_v1.md            # 上游：总架构师系统提示词（v1.3）
│   ├── writer_system_prompt_window_steady_v81.md  # 中游窗口 Lane A：正向稳态主轴轨（@0.85）
│   ├── writer_system_prompt_window_coldcut_v81.md # 中游窗口 Lane B：异构冷切冲金轨（@1.0）
│   ├── writer_system_prompt_cg_steady_v81.md      # 中游亲密 CG Lane A：正向稳态主轴轨（@0.85）
│   ├── writer_system_prompt_cg_coldcut_v81.md     # 中游亲密 CG Lane B：异构冷切冲金轨（@1.0）
│   ├── writer_system_prompt_cg_dialogue_steady_v1.md  # 非 R18 对话 CG Lane A（--preset-mode dual-dialogue）
│   ├── writer_system_prompt_cg_dialogue_coldcut_v1.md # 非 R18 对话 CG Lane B（--preset-mode dual-dialogue）
│   ├── writer_system_prompt_window_npc_v1.md      # 中游：下层/革命军 NPC 专职主笔底座
│   ├── writer_system_prompt_window_v54.md         # 兼容存档：旧版 v5.4 窗口底座（--preset-mode legacy）
│   ├── writer_system_prompt_cg_theatre_v61.md     # 兼容存档：旧版 v6.3 剧场底座（--preset-mode legacy）
│   ├── human_fewshot_pack_v54.md                # 范本预设 heroine（P4=0.914, Ax2=0.945）
│   ├── human_fewshot_pack_cg_indoor_v1.md       # 范本预设 cg_indoor（室内亲密 CG 专用真人范本）
│   ├── human_fewshot_pack_senior_friend_v1.md   # 范本预设 senior_friend（P4=0.951, Ax2=0.795）
│   ├── human_fewshot_pack_npc_vanilla_v1.md     # 范本预设 npc_vanilla（P4=0.929, Ax2=0.821）
│   ├── qa_macro_v2.md                           # 下游：第 2 层独立 6 红灯严审提示词（支持多模态）
│   ├── adversarial_multimodal_critic_v1.md      # 下游：多图盲多模态对抗终审提示词（硬/软分层）
│   ├── qa_character_card_template.md            # 跨项目空白角色底色卡模板
│   └── state_facts_template.json                # 跨项目空白跨章状态事实表模板
├── references/
│   ├── writing-and-brief-guide.md               # 创作定律、Brief 四条减法与多 CG 双轨手册
│   ├── qa-and-evaluation-spec.md                # 架构师、Layer-0 门禁与三层正交 QA 规范
│   └── ops-and-diagnostics.md                   # API 容灾配置与 7 红灯/5 步管线进化 SOP
├── examples/
│   ├── wb_space_station_micro.md                # 84 字零禁令纯正向太空站微舞台词卡（防科幻失焦且不压 P4）
│   ├── canary_set/                              # 3 场金丝雀回归基准 Brief（改主笔/组合器必跑）
│   ├── architect_input_sample.md                # 架构师 5 块输入包样板
│   ├── qa_character_card_eleanor.md             # 《深空当铺》角色底色卡示例（本仓默认加载）
│   ├── brief_window_sample.md                   # 窗口 Brief 样板
│   ├── brief_cg_theatre_sample.md               # 亲密 CG Brief 样板
│   ├── sample_window_v54.txt                    # 窗口样例（离线测试）
│   └── sample_cg_theatre_v61.txt                # 亲密 CG 样例（离线测试）
├── resources/
│   ├── p4_frozen_v3.json                        # 冻结版 P4 v3.0 评估快照（2.5 MB）
│   └── writer_prompt_lock.json                  # 主笔系统提示词/范本/组合器冻结哈希锁（防静默退化）
└── scripts/
    ├── _llm_client.py                           # 共享 LLM 路由、流式与主备自动容灾模块
    ├── probe_writer.py                          # 环境、凭据与全脚本离线自检入口（含主笔锁核验）
    ├── run_canary.py                            # 3 场金丝雀回归门与主笔锁更新 CLI
    ├── run_architect.py                         # 上游：总架构师 CLI + 防越权机械检查
    ├── eval_prompt_gate.py                      # Layer-0：发前提示词硬门禁 + brief_echo
    ├── eval_gauge_p4.py                         # 只读冻结 P4 v3.0 轻量推理引擎
    ├── eval_p5.py                               # Layer-1：P4 主导 + Axis2 + 硬红线/Pareto 门禁
    ├── eval_macro_qa.py                         # Layer-2：隔离式 6 红灯严审与代码硬裁决
    ├── story_state_facts.py                     # 跨章状态事实表校验、分角色投影与下游影响分析
    ├── apply_surgical_fix.py                    # MINOR_FIX 受控定点手术 + L1/L2 双重复验闭环
    ├── insert_cg_cuts.py                        # 多 CG 后置零改写 **切图** 注入器
    └── run_writer.py                            # 中游：统一双轨主笔运行器（含硬熔断账本）
```
