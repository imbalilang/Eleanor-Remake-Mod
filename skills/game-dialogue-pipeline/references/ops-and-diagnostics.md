# API 运维配置与管线工程化排查进化手册（v8.2.6）

---

## 一、API 双通道配置与环境变量

全部脚本共享 `scripts/_llm_client.py`，严格从环境变量读取凭据（绝不硬编码），支持平价主通道优先、遇 429/403/500/503/HTTP 200 软拒答/`QA_INVALID` 自动无缝回退 OpenRouter。

> **Claude 路由硬规则**：调用 Claude（`MACRO_QA_*`、`ARCHITECT_*`、文本与多模态 QA）一律**优先走第三方中转主通道**（本机凭据见 `C:\Users\Administrator\Desktop\ccodezh-claude.txt`，裸域自动补 `/v1` 为 `https://api.ccodezh.com/v1`，模型短名 `claude-sonnet-5-6` / `claude-opus-5-6`），**被拒、拒答、过载或返回 `QA_INVALID` 后才自动回退 OpenRouter**（`~/.openrouter/config.json` / `OPENROUTER_API_KEY`，`anthropic/claude-*`）。严禁跳过主通道直接把 `*_BASE_URL` 覆盖写死为 OpenRouter。

| 变量名 | 默认值 / 回退链 | 说明 |
|---|---|---|
| `WRITER_BASE_URL` / `WRITER_API_KEY` | 回退 `OPENROUTER_*` | 主笔端点与密钥；OpenCode Go 填 `https://opencode.ai/inference/go/openai/v1`（自动附规范 `User-Agent` 与 `x-opencode-session`） |
| `WRITER_MODEL` / `WRITER_API_STYLE` | Go:`gemini-4-argon` / OR:`google/gemini-4-argon`；`responses` | 可设 `chat` 兼容仅支持 Chat Completions 的中转商 |
| `WRITER_SESSION_ID` | 自动生成进程级会话 ID | OpenCode Go 路由缓存会话头 |
| `MACRO_QA_BASE_URL` / `API_KEY` / `MODEL` | 回退 `OPENROUTER_*`；`anthropic/claude-sonnet-5.6` | 第 2 层 QA 独立平价通道（如 `claude-opus-5-6`） |
| `ARCHITECT_BASE_URL` / `API_KEY` / `MODEL` | 依次回退 `MACRO_QA_*` → `OPENROUTER_*`；`anthropic/claude-opus-5.6` | 上游总架构师独立通道 |
| `*_FALLBACK_BASE_URL` / `API_KEY` / `MODEL` | 自动回退 `OPENROUTER_*` 并映射模型名 | 主通道 429/403/503 自动容灾（`claude-opus-5-6` → `anthropic/claude-opus-5.6`） |
| `ARCHITECT/WRITER/MACRO_QA_MAX_TOKENS` | `16000` / `16000` / `8000` | 思考 + 输出总预算（防截断重发，仅按实际输出计费） |

### 常见报错速查
- **`401 / No auth credentials`**：跑 `python scripts/probe_writer.py --key-check` 核验环境变量是否生效。
- **`403 / User location is not supported`**：OpenRouter 走 Google 路线需切美/日/新出口，或优先用无地区限制的 OpenCode Go。
- **`400 / top-level 'system'`**：`_llm_client.py` 已内置自动将 `system` 折叠进 `user` 指令重试。
- **`403 / 第三方中转敏感词拦截`**：配置 `OPENROUTER_API_KEY` 后自动回退至 OpenRouter。
- **`finish_reason=length` 截断**：调大 `--max-tokens` 或 `*_MAX_TOKENS` 环境变量。
- **`400 / temperature is not supported`**：`_llm_client.py` 已内置温度自动降级，遇不支持 `temperature` 的模型/中转自动回退默认温度并在 `SUMMARY.json` 记为 `fallback_default`。
- **第三方中转 L2 偶发 `QA_INVALID`（丢系统提示漂移）**：若平价中转（如 `ccodezh`）偶发丢弃 `qa_macro_v2.md` 系统提示词、输出自由 Markdown 报告（如自创“黄灯/完成度 60/100”甚至建议补加被禁的 `唇角微翘` 旁白），Fail-Closed 门禁会自动判 `QA_INVALID` 拦截，**绝不采纳其越界修改建议**；常规无图窗口场切回 OpenRouter 补跑标准 L2，多图 CG 场在已有盲多模态对抗终审（`adversarial_multimodal_critic_v1.md`）覆盖时不必反复空刷中转站文本 L2。
- **并发红线、预占锁账本与双轨可观测**：默认且硬锁 `--concurrency 2`；发前通过跨进程排他锁预占抽位并检查单次请求体 `≤16 MB`；每轮在控制台与 `SUMMARY.json` 显式输出每抽 `lane / preset_id / temp_note / request_bytes / finish_reason / cost_usd / macro_qa_status` 以及 `cross_lane_jaccard_4gram`（若长期 `>20%` 说明 Brief 过细或未开启 `--preset-mode dual`；两稿无有效 4-gram 时记为 `null`）；未获批/失败轮次一律返回非零退出码 `6`。

---

## 二、七大管线异常红灯（出现任一条，立刻停产排查管线本身）

1. **良率与成本异常**：单章 **2 抽全败**、整批单抽过线率 `<20%` 或逼近 **6 抽（3 轮）熔断线** → 严禁靠继续赌概率堆抽。
2. **标尺错位**：抽稿用 `generic` 折、验收用真实路线折（`maid/love/dual/rev`），导致误判重抽。
3. **QA 长期零拦截**：第 2 层连续 10+ 篇全是 `PASS` → 多半因喂了同源 Brief、提示词过宽或代码放行了 `MINOR_FIX`。
4. **门禁高误杀**：新规则把历史高良率 Brief 或纯人类原稿成片拦下 → 规则过粗，立刻回测 FPR。
5. **Goodhart 扭曲副作用**：Agent 为躲规则写出半文言躲重合、把逗号硬换句号造电报体、或刷固定口头禅凑分。
6. **数据泄漏假高分**：提示词举例词直接照抄了标定测试集原句，换未见章节即失灵。
7. **Brief 越界代写与跨抽复读**：Brief 偷渡无引号成品台词或口语预嚼，导致主笔两抽同卵复读（`echo_4gram ≥ 25%` 或跨抽共抄 `≥2` 句），或为躲 QA 现场编造伪设定词。

---

## 三、标准五步工程排查与进化闭环（SOP）

1. **先查账本与反向测范本**：汇总 `SUMMARY.json` / `FAILURE_DIAGNOSIS.md`，拆出分轨道良率、拦截 Top 原因、4 维特征对照与抽数黑洞榜；**铁律：先用冻结 `P4` 与 `Axis2` 反打范本包自己**（若范本自身 `P4 < 0.70` 或 `Ax2 < 0.65`，先换范本再谈良率）。
2. **坚持「治上游、不降标、不伤质」**：绝不放宽 `P4`/红线/思考预算换虚假良率；把高频人工盲区焊死进前置门禁（`eval_prompt_gate.py`）与账本硬熔断（`run_writer.py`）。
3. **双向标定（Recall × FPR）+ 去泄漏**：
   - 提示词门禁须同时在历史全灭集（验高拦截）与历史高良率正集（验低误杀）离线回测；
   - 第 2 层 QA 须剥离测试集原词，并在①旧 QA 放行的瑕疵稿、②完全未见的抽样稿、③纯人类原稿对照三组实盘验真（确保纯人类 0% 误杀）。
4. **无上下文独立子 Agent 盲测（防黑盒与 Goodhart）**：每当改造门禁/诊断报错报告，派一名禁读源码的 `research` 子 Agent 仅看报错修稿，检查 CLI 参数能否直接跑通、是否被吓出文言/电报体变形；修正报错引导后再派第二名全新盲测员复测至 1 次改对、零变形。
5. **单因子变更 + 单元测试封板**：每次只修 1–2 个明确病灶，将回归用例写入各脚本 `offline_self_test()` 并挂入 `probe_writer.py --offline`，全绿（`RESULT: PASS`）方可升版投产。
