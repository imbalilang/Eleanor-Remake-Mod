# 人物美术与 CG

本项目亲密 CG 使用 [game-art-pipeline v3.0.0](skills/game-art-pipeline/SKILL.md) 和 [Eleanor 资产包](skills/game-art-pipeline/packs/eleanor_story_expand.json)。唯一派发入口是 [tools/cg_gate.py](tools/cg_gate.py)，命令与验收要求见 [CG_GATE.md](docs/CG_GATE.md)。本仓库锁定的版本与资产包决定实际派发。历史账本只读，历史试验和模型参数记录不参与新镜头派发。

处理 CG、分镜、提示词或美术验收前读[项目创作原则](docs/PROJECT_PRINCIPLES.md)、[美术入口](Art/README.md)和[事件 CG 规范](Art/SCENE_CG_STYLE.md)。亲密事件复核[亲密场景与保留决定](Art/SCENE_CG_STYLE.md#亲密场景)、上次选稿、作者修正和[逐镜记录](docs/CG_PROMPT_TEMPLATE.md#逐镜记录)。先定 CG 顺序，后配合整章文案。仅委托美术时保留正文。

- **先判断是否需要改图**　按 [v3 处置规则](docs/CG_GATE.md#制作前判断)区分保留、重选、新增、局修、校准和重制。按 Art/cg-chapters 的实际播放路径复核连戏。先查实再改，修改前记录可见问题、真源、收益和退化风险。已入选稿有明确失败证据时，可在精修前递补同轮独立达标的现有候选。禁止覆盖初选。
- **锁定镜头**　作者未指定图 1 时查 D:\Download\涩图参考、G:\我的云端硬盘\参考图、《棕色尘埃2》官方画面与可用画集，按[图 1 选取规范](Art/CG_REFERENCE_SELECTION.md)用 ref-scout 联查 R18Hub 与构图索引。作者指定图用 --author。新增与重制由主审填写本地原图与横裁比较记录，经 ref-check 打开实际附件，填写 inspection.json 的保留与排除依据，再 lock。按[选图要求](Art/SCENE_CG_STYLE.md#图-1-的主动选取)选择每路单一构图，预裁 16:9。单人近景目标 14%，下限 13%，双人或全身每人 9.5%。核对立绘、统一表情、全身服装、支点、光向及连续性。
- **派发**　新增与整体重制一轮并发两路，可用两张不同机位的图 1。共享身份、服装、可选光影切片与 80–300 词英文正向提示。常规 OpenAI 与 Grok 1K，特殊组合 Seedream 5.5 与 Grok 1K，遵循 openrouter-image-gen。局部校准单次内置编辑，锁定现役底图、修改目标与保护区。禁用串行回退、手改附件和自动重试。
- **择优与止损**　新锁先按[无分数初看](docs/CG_GATE.md#无分数初看)逐张独看，cold-seal 后才匿名排序，起稿至少 8 分。重制对现役逐项比较身份、表情、构图、服饰、空间与画风，六项无退步且至少一项提升，局部校准须修复目标并复核保护区。胜稿按需一次 Grok 画风校准、一次 OpenAI 安全局修。单路至多 3 次请求，同一事件、槽位及任务号至多两轮共 6 次。失败计请求、单列有效出图。双败或两处结构硬伤停止该轮，保留记录。
- **交付**　按[复核流程](docs/CG_STYLE_REFINEMENT_WORKFLOW.md)检查机械轨。预先声明的近景按可见区域测量，弱匹配和不可测项须双审分别给出证据，未解决前禁止通过。核对完整的五项像素测量、原图、双板与脸板。像素 4/5 须双审逐项解释，3/5 及以下另对照母图与同级标尺。制作人和独立盲审分别提交 G1–G5、身份、表情及五项连续性证据，校准加目标与保护区，修改稿逐项核对七项变化，全部 PASS 且各自至少 7.8 分。大改换新盲审。作者审阅用 author-preview，正式交付须通过 verify。校准退步或停轮时可用 reassess 离线复评入选原稿，另存理由与双审，不覆盖历史、不恢复派发。候选单独存放，归档、实装和发布按用户授权范围执行。

立绘、表情和所有 CG 参考[《少女当铺》的人物画法](Art/ART_REQUIREMENTS.md#人物画法)。保留成年身份，绘图提示省略具体岁数和外表年龄。以定稿立绘或统一表情校准五官，避免埃莉诺中脸拉长、眉眼过锐、下颌变硬或妆感过重。事件画风母图使用《一起醒来》，结局另按原作样张。

# Claude API 调用通道优先级

后续凡通过 API 调用 Claude（架构师、Layer-2 文本/多模态 QA、评审脚本等），一律**优先使用第三方中转主通道**，仅在**被拒、触发内容拦截/拒答、限流过载、报错或 `QA_INVALID` 后**再回退到 OpenRouter：

- **主通道（优先）**：读取本机凭据文件 `C:\Users\Administrator\Desktop\ccodezh-claude.txt`（`Url` 补 `/v1` 即 `https://api.ccodezh.com/v1` 及其中 `Key`），模型使用短名（如 `claude-sonnet-5-6`、`claude-opus-5-6`）；勿将明文密钥写入仓库文件、日志或回复。
- **回退通道（被拒/失败后）**：自动回退至 OpenRouter（凭据与代理见 `C:\Users\Administrator\.openrouter\config.json` 或 `OPENROUTER_API_KEY`，端点 `https://openrouter.ai/api/v1`，模型映射为 `anthropic/claude-*`）。
- 运行 `game-dialogue-pipeline` 等脚本时保持 `MACRO_QA_*` / `ARCHITECT_*` 走主通道 + `*_FALLBACK_*` 指向 OpenRouter，**禁止绕过主通道直接把 `*_BASE_URL` 写死为 OpenRouter**。
