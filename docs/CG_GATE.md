# 亲密 CG 派发与验收 · v3.0.0

从项目根目录运行 [cg_gate.py](../tools/cg_gate.py)。[资产包](../skills/game-art-pipeline/packs/eleanor_story_expand.json)管理真源与并发组合，[模板](CG_PROMPT_TEMPLATE.md)说明参考分工。只有 `dispatch` 会调用付费接口。候选目录与 `Textures` 分开，旧账本只读，2.6 在历史输入仍可校验时可 verify 与导出。

## 制作前判断

先运行 `python -B tools/cg_gate.py . sync-check` 和 `python -B tools/cg_gate.py . chapter-check`。前者报告本机与仓库差异，仓库副本决定实际执行。后者用首图映射、正文切图、分支、相册与实装文件交叉核对[章节表](../Art/cg-chapters)。v3.0.0 沿用 v2.9.2 资产包字段格式。旧版本禁止新派发，历史候选只在源文件及校验值匹配时可复核。已停轮的 v2.9.2 复评写在独立目录。

1. 在 shot.json 的 director 中先填 action 和 reason。KEEP 表示保留，RESELECT 表示参考图本身不合适，两个决定均不能锁图。生产时再填 preserve，说明不能丢失的表演、姿态或视觉特征。NEW 对应 new，REDESIGN 对应 redesign，LOCAL_FIX 和 CALIBRATE 对应 calibration。
2. 使用游戏事件键与槽位，如 love_night_bathhouse 和 03。已登记事件按 [章节表](../Art/cg-chapters)继承 continuity 和 chapter_prev，勿在 shot.json 重复填写。每镜 changes 只改本镜发生变化的项。sequence 按连续动作检查，montage 保留机位变化，exclusive 分支只与同一路径连看。已有槽位须传对应 original。独立单图写 standalone_reason 与五项 continuity。未登记的新章节可用 chapter 指向镜头目录内的共享 JSON，结构同章节表。
3. `python -B tools/cg_gate.py $shot plan` 检查处置及实际继承内容。审核使用完整章表、真源及保护要求。生成器只接收本镜参考和英文方向。章节文件发生变化后，已锁输入失效，须重新检查。
4. 新增和重制先按[图 1 选取规范](../Art/CG_REFERENCE_SELECTION.md)执行 ref-scout。主审对照原图、16:9 裁框与相邻镜头，填写 .cg-refs/review.json 后执行 ref-check。作者指定原件时用 --author，局部校准跳过选图。使用 R18Hub 时走[检索和反馈](../Art/R18HUB_REFERENCE.md)。图 1 的预裁文件与原始来源在 lock 及 draft 预览时复核。项目资产包保留原混元显式路由 hunyuan，常规与特殊组合不变。模型只在起稿前选择，禁止失败后串行改道。

## 准备镜头

使用 Python 3.11、Pillow、项目质检依赖和本机 DWPose 权重。真实派发另需 Node 20+、本机 `openrouter-image-gen` 和它支持的凭据。密钥不进项目文件。先在独立目录填写 `shot.json` 的意图、人物、场景和连续性，再找图、预裁到 16:9、补齐测量框。以下为字段示例，裁框须按本镜目检填写。

```json
{
  "event": "example",
  "slot": "02",
  "mode": "new",
  "campaign": "example-02-first",
  "director": {
    "action": "NEW",
    "reason": "本段缺少正面回应镜头",
    "preserve": "抬眼和手触柜沿的支点"
  },
  "standalone_reason": "单图事件，没有同场邻镜",
  "continuity": {
    "costume": "沿用首镜围裙肩带和裙边",
    "props": "同一盏笼灯",
    "space": "保持卷帘门与墙角的相对位置",
    "light": "右侧暖光",
    "performance": "从迟疑转为微笑"
  },
  "pose": "pose-16x9.png",
  "shot_type": "intimate",
  "cast": [{
    "char": "eleanor",
    "expr": "warm_smile",
    "outfit": "eleanor_maid",
    "face_box": [0.35, 0.10, 0.68, 0.48],
    "outfit_box": [0.12, 0.24, 0.88, 0.98]
  }],
  "scene": "lower_deck_steel_wall",
  "light_box": [0.02, 0.05, 0.18, 0.42],
  "direction": "A narrow metal alcove surrounds her as she smiles softly in the warm amber light from a small lamp.",
  "peer": "cg02_intimacy",
  "inspected": true
}
```

- `pose` 相对镜头目录或使用绝对路径。图 1 唯一决定姿态和机位。`shot_type` 默认 `intimate`，单人脸高目标 14%、下限 13%。双人自动选 dual，或显式 fullbody，每人至少 9.5%。不出脸仅适用 pov_headless。全景和无头主观镜头显式选 `wide` 或 `pov_headless`，只豁免脸高阈值，仍需检测到可比对的人体。无头镜头提供肩颈所在区域作为定位框。
- `cast` 按图中人物顺序列 1–2 人。`expr` 可选，来自统一表情表，省略用高清立绘。`face_box` 标记图 1 的脸，`outfit_box` 在对应全身立绘上裁去脸和多余配饰，保留完整衣服。`scene` 必填。可选 `light_box` 从场景真源提取无脸光影，面积小于半幅。所有框用归一化的左、上、右、下坐标。
- `detail_boxes` 可给出手等细节框数组，`lower_box` 可指定下肢框，`chapter_prev` 为按剧情顺序排列的项目相对路径数组。`peer` 选择同级标尺图。`inspected` 仅在核实真源、支点、肩颈、服装与机位后填 true。
- `direction` 可写英文短段，复杂镜头可用含 `composition`、`performance`、`wardrobe`、`setting` 四个非空英文段落的对象，依次锚定机位与接触、情绪与视线、衣饰细节、场景与光向。含自动补全的完整提示为 80–300 词，复杂镜头建议 120–300 词。常规组合为 OpenAI GPT Image 2.6 Flare 与 Grok 1K。资产包 `alternate_outfits` 中的高叉服装或显式 `alternate: true` 的镜头使用 Seedream 5.5 1.5K 与 Grok 1K，预先决定组合。

### 参考图分工与可见区域

新锁使用 `evidence-v1`。旧锁保留原判定规则，不能按新规则补签或再派发。所有选图和附件审核都由制作方完成。

- 图 2 只提供立绘或统一表情的五官与头发。`cast[].identity_trim` 可在脸片内二次裁切，宽高各保留至少 55%。革命军内搭使用表情格时默认去除顶部金珠及两侧耳坠区域，仍要看眼角、耳边和下颌。提供显式裁框时以该框为准。
- 图 3 可在服装旁附 `cast[].accessories`。每项写 `name`、`source`、`box`，来源可用 `outfit`、`design`、`original` 或从零开始的 `peer0` 等同章邻镜。每个细节最多占原图 12%。例如核对蓝星领饰与狗牌的形状、长度和连接。衣装与饰品冲突时先换裁片，避免两套领饰同时入图。
- 图 4 的 `light_source` 默认 `scene`，有现役图可用 `original` 搭配 `light_box`。只取环境与光色，排除人物。
- 单一主脸的头肩近景在 ref-scout 前声明 `framing` 为 `head_shoulders`，不能配置 `lower_box`。仅当画面含另一人的部分身体时，用 `support` 英文说明支点和出框位置，例如肩线延伸至衣领、后颈在上边界自然出框。两张可见脸仍按双人镜头处理。近景不测画外下肢。图 1 锁定仍须通过严格检测。

## 任务和批次

- 同一任务用固定 event、slot、campaign 三个非空字符串。每路从其原始构图追踪到终稿。可选 pose_b 与 cast_b，后者是按 cast 顺序给出的 B 路脸框数组。姿态图必须预裁，不变形拉伸。刻意倾斜写 tilt_reason，不能豁免人数和脸高。
- new 为新增。redesign 重制须标明 original 正式资源及 original_boxes 原脸框数组。现役全图留作竞稿对照，只允许按下述规则提取局部配饰或无人环境。calibration 校准须提供同一份 original 与 pose、英文 target 以及 edit_boxes 可修改框数组，单次内置生图。已登记镜头自动引入同分支邻镜。确无邻镜时用 standalone_reason 写明原因。
- 局部校准使用 dispatch draft 返回的原样参数调用一次内置工具，以 finish <生成文件路径> 登记，失败用 finish error。手工回填仅用于这个通道。查看目标区与保护区的平均绝对色差，核对是否改动了不应变化的脸、手、轮廓、衣饰或光影。保护区漂移必须单独说明，无法接受时停稿。

## 锁图与派发

```powershell
$shot = 'Art/当前镜头'
# 新增或重制须完成选图记录。局部校准从 lock 开始。
python tools/cg_gate.py $shot ref-check
# 查看返回的 sheets 和 prompt，填写 inspection 指向的审核记录。
python tools/cg_gate.py $shot lock
python tools/cg_gate.py $shot preview draft
```

核实原件后才写 `inspected: true`。`ref-check` 生成实际附件预览和 `.cg-refs/inputs-*/inspection.json`。逐张查看，在表内填 `reviewer` 和 `checks` 下每张的 `keep`、`exclude`、`status`。记录保留的特征、已排除的干扰及依据。仅全部 PASS 才可锁定。改镜头、提示或素材后重跑 ref-check，旧记录不会被覆盖。禁止手改导出的附件。

`lock` 运行资产包预检、服装归属校验和景别实测。在 `cg-gate` 查看实际身份、服装和可选光影切片。目检顺序、裁框和完整提示。`preview` 给出一次性令牌，重新检查附件和请求体积，单路必须小于 16 MB。预览失败不扣费。已锁定输入有误时保留该轮记录并重新锁定修正后的方案。

```powershell
python tools/cg_gate.py $shot dispatch draft <预览令牌>
# 收到图像并完成回执后，只交出 cg-gate/cold/ 给初看者。填 observations.json 后执行
python tools/cg_gate.py $shot cold-seal
# 再填匿名 judge.json，按胜者分数 elect。根据返回的胜者选择 compare 参数。
python tools/cg_gate.py $shot elect 9.0
python tools/cg_gate.py $shot compare b
```

`dispatch draft` 只调用一次，内部并发发出两路请求，各 1 张、零重试。`a` 是 OpenAI 或 Seedream，`b` 是 Grok。图 1 可分别指定，其他参考和提示共用。请求先独占登记，每路独立回执。对成功稿自动运行 `--triage`，一路失败保留另一路。失败回执不计有效出图，不自动追加费用。两路都不合格先复盘图 1。不要换目录重放同一请求。

- **可选第三方 OpenAI 通道（`--openai-channel ccodezh`）**：默认走 OpenRouter（`openai/gpt-image-2.6-flare`）；如需免代理直连 `api.ccodezh.com` 的 `gpt-image-2.6-1k`，可在 `preview` 与 `dispatch` 同时显式传入 `--openai-channel ccodezh`（或设置环境变量 `CG_OPENAI_CHANNEL=ccodezh`），并在 `dispatch` 传入 `--ccodezh-key-file <本地Url/Key文件>`（或环境变量 `CCODEZH_IMAGE_KEY_FILE` / `CCODEZH_API_KEY`，密钥仅注入子进程环境、严禁入库或落盘日志）。该通道仅替换 `OPENAI` 路（双路 `draft` 时 `a` 走 `ccodezh` `1280x720` 输出 `1672×941` 16:9 PNG、`b` 仍走 OpenRouter Grok 1K；`repair` 局修走 `ccodezh` `1024x1024`），并复用本机 `codexzh-image/scripts/image.mjs`。

## 无分数初看

新锁定的镜头启用 `cold-v1`。旧账本按原记录复核，不补签。沿用匿名初选人，无需再加一轮模型调用。独立初看者先只收 `cg-gate/cold/`，看编号运行图、逐人立绘脸、身份与衣饰真源、母图和当前播放路径上的镜头。不得交出上级目录、提示词、修改目标、历史分数、来源或模型。程序隔离材料并记录先后顺序，审阅者是否确实独立仍需协调者负责。

- 先看每张图本身。按 `facts.json` 核对当前镜、前后镜与允许变化。不同支线互不继承，蒙太奇不默认连续。无序参考只看环境。立绘规定角色特征，表情由现场决定。
- 填 `observations.json` 的 reviewer 和每张图的每一项。逐人写身份与神态，再分别写支撑、局部质感和连戏的具体可见证据。不得只抄统一结论。合理遮挡按可见部分判断，缺证据时不猜测。
- 初看时使用 CLEAR、LOCAL、FAIL 或 UNCERTAIN。先核实存疑再封存。空缺、额外项目、改图或改签会阻断后续流程。封存只开放评分，不表示合格。全部 CLEAR 才能标 usable。单项 support 或 surface 的 LOCAL 可进入既有修补流程，必须填明具体原因且 usable 为 false。其他警报为 HOLD，不能靠分数覆盖，也不自动生图。内置校准只允许一次，不能以 LOCAL 继续修补。双败照常停轮。
- 内置编辑完成 `finish` 后同样执行 `cold-seal`。对已验收重制稿使用 `finish --style` 时，改填 `cg-gate/scene/cold/observations.json` 并运行 `cold-seal --scene`。旧锁没有 cold_read 时沿用原选票流程。
- 定向校准的 `compare` 另给 `qa/<候选>-protected.png`。从左到右为底稿、修改稿和三倍绝对差分。face 与 detail 行比较完整区域，即使区域允许编辑也要确认无退步。peak 行按区外绝对差总量选一个 96×90 格，编辑区清零。两位终审在各自的 `protected_regions` 逐项填 status、evidence，全部 PASS 才能通过。峰值只供定位，不替代全图复查。
- 二轮预占前逐路检查同任务历史首稿，比较通道、模型、参数、合并空白后的提示和按顺序的附件内容摘要。前轮相同请求已出图则整批拒绝，未出图的错误回执仍计原次数。换目录、改文件名或只改审阅意见无效。既有重选和预算约束继续生效。

### 如何判断改动有没有用

借鉴 [game-dialogue-pipeline v8.2.2](../skills/game-dialogue-pipeline/SKILL.md) 的五个做法。它们针对的是可测的制作错误。

| 文案做法 | 本项目对应操作 | 验证边界 |
|---|---|---|
| 主笔只收必要戏核，独立审稿不读主笔 brief | 初看材料仅包含画面、角色真源、播放路径与客观事实 | 无法保证评审忘掉已经读过的内容，需用独立上下文 |
| state_facts 区分必真前情和分支 | 按路径展开每一镜的角色状态变化，标明当前镜 | 检验参考图使用是否合理，不强求三镜同一造型 |
| 最终载荷检查与失败熔断 | 二轮预占时去重，原有限额保持不变 | 内容摘要能识别原附件改名，重编码后不保证识别 |
| 机器裁决与定点修改复验 | 先封存无分数观察，再验单项变化与编辑区外证据 | 高分不能消除已报问题。没有报出的缺陷仍需另外验证 |
| 提示锁与金丝雀 | `art_surface_lock.py` 锁死生成拼接器、冷看/终审口径与模板哈希，配离线金丝雀更新门与 `probe_art_pipeline.py --offline` | 只检查生成提示与评审口径漂移，仍需独立未见样本验证泛化 |
| 发前载荷体检与硬/软分层 | `cg_prompt_gate.py` 拦截脸龄词/写实词/高密度负向词并预警宽幅服装磁吸与双人亮度不对称；终审与冷看内嵌 G1–G5 定义并区分硬伤与 `soft_notes`（≤2 条不阻断 PASS） | 预警仅作前置风险提示，不替代人工目检参考图 |
| 账本故障闭合与跨事件影响面 | SQLite `calls` 强制 `IN_FLIGHT` 预占 + `PRAGMA quick_check` 损坏停机 `CORRUPT_LEDGER`；失败/停轮自动落盘 `FAILURE_DIAGNOSIS.md`；`hunyuan_no_recursion` 防套娃；`asset-impact` 查共享真源影响面 | 异常红灯在 `stats.anomalies` 自动提示，需人工诊断而非自动放宽阈值 |

运行 `python -B tools/cg_gate.py . stats --current --reading cold-v1` 查看新流程，用 `--reading legacy` 分离旧锁。没有作者决定时通过率为空。作者决定只统计已登记结果，不能由此推断未经送审的误拒数。比较漏检与错拒需另取未见样本，预先锁定作者取舍与具体问题，分别统计正确放行、错误放行、错误否决、问题命中。不能拿已用于修改流程的 22 张样本证明泛化提升。

### 匿名排序

封存后将 views.png、立绘及表情真源、同景别标尺、任务与连续性要求交给评审。勿交出映射、模型、旧评分或文件名。填写 judge.json 的 reviewer、best（匿名编号）、reason、各视图 score、defects（结构硬伤数）、verdict、face、composition、usable（首稿无需再生成即可采用时为 true）。新增有可取胜稿用 USABLE，重制明确提升用 GENUINE_UPGRADE，校准完成目标用 TARGET_FIXED。先逐张记录，再排序。逐图 verdict 可用对应模式的合格结论、REJECT、SIDEGRADE 或 ORIGINAL。elect 的分数必须与首选视图一致且至少 8 分。两处结构硬伤停止本轮。仅有修补价值时可将 usable 标为 false，并填写 repairable 和具体原因。compare 输出绑定原图、双板、脸板、像素和两份独立审阅表。

原图胜出、持平或双败时填真实评价并运行 python tools/cg_gate.py $shot stop "原因"。旧轮停止后允许更换构图再开一个目录，保持同一任务号。每条候选路线含首稿最多 3 次，任务最多两轮共 6 次请求，失败另记。全局登记位于 Art/.cg-campaigns/requests.sqlite3，禁止删除、改号或改目录重抽。

## 递补已有候选

首选 compare 后若审阅人明确记录了 FAIL 和证据，先核对原图与真源，确认失败后可运行 `python -B tools/cg_gate.py $shot promote "核实后的否决理由"`。只允许在精修、停轮、复评和通过前递补一次。另一稿必须在原匿名选票里独立过线且 usable 为 true，无结构硬伤，重制还必须明确胜出现役。重新 compare 递补稿并完成双审。保留 selection.json、失败记录和独立 promotion.json。递补不派发、不补分、不恢复任何额度。两稿都不合格则 stop。

仅比较两轮提示词时，运行 `python tools/cg_gate.py $shot prompt-study $other`。两目录须已锁定。工具逐路比较事件槽位、模型、参数、通道和附件顺序与哈希，返回两段提示、词数和有无请求记录。它不会派发、预留额度或判断画面优劣。相同输入不能排除模型采样波动。

停轮可加 `--cause reference|identity|anatomy|rendering|continuity|regression|no_upgrade|provider|other`，stats --current 单独统计 v3，默认 stats 汇总全部版本。用 `stats --current --policy legacy` 与 `stats --current --policy evidence-v1` 分开查看同版本改造前后的记录。统计分列停轮原因、未完成选票、递补及作者决定。历史原因缺失时保留 unclassified。`campaigns` 按事件、槽位、任务号合并两轮，`requests_per_campaign` 含失败请求。`verified_campaigns` 统计已有验收凭据的任务。`final_acceptance` 是明确获批或已实装的任务数除以有作者决定的任务数，同任务任一轮获批只计一次。未决定单列，分母为零返回 null。`draft_yield` 只反映已填选票的首稿判断。

## 可选修正

在修图前先核查建议。局部校准直接在 director.challenge 中填下列对象。已有胜稿运行 `python -B tools/cg_gate.py $shot challenge style` 或 `challenge repair`，基于校准稿修手时改用 `challenge repair --parent style`。在镜头目录生成的 style.review.json 或 repair.review.json 中保留 base_sha256 并如实填写。KEEP 和 HOLD 都不会放开派发。核查真实问题后才填 FIX。

```json
{
  "decision": "FIX",
  "axis": "rendering",
  "visible_issue": "运行图暗部被连续排线压黑",
  "source_check": "对照画风母图及相邻镜，同光向仍有多余排线",
  "benefit": "恢复脸颊与暗部轮廓辨识度",
  "risk": "保住眼睑弧线与靠肩接触"
}
```

普通 style 目标为 rendering，局修 repair 为 anatomy，换景或定向校准依实际选择。任一字段缺失、底图变化或缺少可见收益证据时不得派发。

每种最多一次，仍用 `preview <步骤>` 后再 `dispatch <步骤> <预览令牌>`。两处及以上结构问题回到选图，禁用连续补丁。

- `style` 用选中稿和 `Art/cg_style_master.png` 校准一次 Grok 1K，已达标可跳过。随后 `compare style`。
- `repair` 仅处理终审发现的一处手或肩线瑕疵。先检查安全方形区域，填写镜头目录的 `repair.json`。`parent` 为已审的入选稿或 `style`，`audit` 取对应 `compare` 返回的摘要。`tile` 是原图的像素 x、y、边长。`mask` 是相对方块的像素左、上、右、下。确认方块仅含安全局部后填 `sfw`。只传核对过的方块给 OpenAI，原位羽化，蒙版面积最多 5%。先看 patch-zoom.png，核实指节、方向与蒙版，执行 python tools/cg_gate.py $shot merge "局部复核证据" 后再跑 compare repair。

```json
{"parent":"b","audit":"替换为本次摘要","defects":1,"area":"hand","evidence":"填写局部证据","sfw":true,"tile":[60,100,256],"mask":[40,50,164,180]}
```

## 复评与预览

重制稿在匿名初选后逐项对照现役，终审双方再次独立填写 `vs_original` 的身份、表情、构图、服饰、空间与画风。每项都要写证据，入选稿至少一项 BETTER，其余为 SAME 或 BETTER。表情张力、支撑者出框、饰品形状和人物身份分开查。任何一项退步或未确认都不能用总分抵消。

`REVIEW_REQUIRED` 保留原始警报。位移超过 15% 且边缘相关峰值至少 0.20 时拦截。相关峰值低于 0.20 仅说明匹配不可靠，阈值为初始经验值。近景漏测肩部或脸、局部支撑者被识别为第二人，以及允许复查的偏移，需双审对照原图与图板，在 `pose_review` 逐条填 PASS 和具体证据。漏测脸时各自在候选图上填 `eyes_chin`，按画面从左至右双眼中心、下巴顺序，三组归一化坐标。眼中点至下巴按 16:9 换算须达到画高 13%，对应点归一化距离不得超过 0.05。未知警报、缺检测报告、可确认的结构错误均拦截。仍有歧义时停稿，禁止通过追加绘图跳过复核。

`compare` 核对硬性结构、取景、原图与图板，报告 `diagnostics`。五项像素测量必须齐全。角色身份、表情、人体、服装、空间、表演和连续性等所有人工检查仍须双方独立通过，每人至少 7.8 分。G5 始终由视觉审核决定。

| 像素结果 | 双方各自需填写 |
| --- | --- |
| 5/5 AUTO | 免像素例外说明，保留 G5 证据 |
| 4/5 REVIEW | 在 `pixel_notes` 中按超界指标名记录实测结果、对应区域及判断依据 |
| 3/5 及以下 DEEP_REVIEW | 逐项填写 `pixel_notes`，另用 `benchmark_note` 记录与画风母图和同景别标尺在 960 下的对比 |

发色优先看色相，结合明暗和饱和度，保留中性光诊断。非 PASS 或缺少可靠的发色遮罩时两人分别在 `hair_note` 记录光源、发束取样和结论。详见[发色标准](CG_STYLE_CONTRACT.md#hair-colour-qa-gate-2026-11-23)。真实偏色、人体错误或无法判定均不得签 PASS。

```powershell
python tools/cg_gate.py $shot compare b
python tools/cg_gate.py $shot adversarial-qa b
python tools/cg_gate.py $shot author-preview b
python tools/cg_gate.py $shot reassess b "校准后脸部过暗，回查原稿在实装尺寸下的脸部与光向"
```

- **v3.2 主 Agent 反方公诉（第一主力，`--prosecutor-only`，$0）∧ `adversarial-qa` 独立异构补盲（第二层 AND 门）**：
  - **第一主力（主 Agent 有罪推定反方公诉）**：出图后先跑 `python -B tools/cg_adversarial_qa.py ... --prosecutor-only`（零费用）产出 **1:1 等头高四图公诉板（`panel_2_faces_identity.jpg`）+ 三联色条 + `prosecutor_indictment.json`**，主 Agent 必须先切换反方公诉视角逐条核查 5 项（额头与眉心刘海、发束粗细与发质、脸型年龄感、跨镜发色/线稿/罩杯剪裁、多项偏移叠加一票否决），任意实锤或 ≥2 项叠加漂移直接内部打回，严禁把对抗主力外包给外部模型。
  - **第二层正交补盲（`adversarial-qa`）**：仅在主 Agent 自诉通关后启用，不喂丑原图/提示词/打分，且**剥离制作方主观外貌形容词（防自我欺骗）**，强迫其直接肉眼对照图 2 等头高真图与图 1 三联；**仅使用作者明确配置的 Claude 接口（`ART_QA_*` / `MACRO_QA_*` / `--api-key-file`，走 Anthropic 原生 `/v1/messages` 协议，默认 `claude-sonnet-5-6`，代码硬禁止静默回退到 OpenRouter 或未授权模型）**，按 `adversarial_art_qa_v1.md` v1.2（含多项漂移叠加 `REJECT`）判 6 红灯并落盘 `<候选>.adversarial_qa.json`，命中关键红灯由 Python 代码强制 `REJECT` 锁死 `verify`。主 Agent 与外部 QA 构成严格 AND 门，任一否决均阻断交付；垂坠裙下臀腿 3D 解剖与房间透视仍由 DWPose 与人工终审兜底。

- `author-preview` 只读返回带 AUTHOR_PREVIEW_ONLY 状态的 960 审阅图路径与诊断。先执行 compare。预览不代表验收、归档、实装或发布。
- 原稿已入选且初判可直接采用时，校准后仍可对原稿独立走 compare 和 verify。初判只能修补、已停轮或确需重新评级时，用 `reassess` 加理由另起复评。只对入选稿或其校准、局修结果开放，不能换掉匿名胜者或更改原稿。保留原始评分、两轮六次限额与首稿统计。
- 在返回的 `cg-reviews/<候选>/` 中两人分别填写新表，保留原摘要与 `reassessment`，各自用 `reconsideration` 对原问题给出复查结论。禁止照搬原评分或代签。签完仍须走同一 verify 和导出，复评不能恢复付费调用。停轮后补做的板和决定另存至 cg-reviews，既有账本只读。v2.6 沿用历史规则。

## 发给作者前的自检

主审自己回答[基于作者历次反馈的 16 问](../tools/cg_adversarial_qa.py)。在 `--prosecutor-only` 的 `producer_questions` 中先看问题，打开本镜原构图、角色立绘、服装真源、同章运行图及本稿检查板。按实际画面逐人、逐手回答。用 960 运行图检查整体和局部画法，再放大核对指节等细节。问题不传给生成器或独立盲审。

在 `compare` 或 `reassess` 生成的 `*.producer.json` 中填一次 `self_check`。每题填 `status` 和 `evidence`，简记所比真源、画面部位和可见结果。符合填 `PASS`，确有冲突填 `FAIL`，依据不足填 `UNCERTAIN`，不适用填 `NA` 并说明遮挡或适用条件。手只露出一部分时仍要检查能看清的部分。不能用“整体不错”代替逐题判断，也不能因为题目提到某种缺陷就认定有错。

发图前查看 `author-preview` 的 `self_check`。主审先查清 `pending` 和 `issues`，将确实存在的问题同步到对应终审项，按原有修复与止损规则处理。不要把内部排查或逐题确认交给作者。旧表没有这些问题时按同一清单离线复核，原账本只读。`resolved` 仅说明问题已填写且没有报告未决项，不验证视觉判断的准确性，不代替双审和 `verify`。

## 终审与交付

修改稿的两位审阅人分别填写 comparisons。identity、expression、anatomy、composition、costume、rendering、performance 逐项给出 change 和 evidence。目标必须 BETTER，其他项只能 SAME 或 BETTER。WORSE、UNCERTAIN、缺项及无证据一律阻止交付。校准后再局修时，同时检查局修相对校准稿、整张结果相对初选稿。若退步，保留较好的已通过版本或按原规则复评。已登记章节另填 playback_note，检查实际播放路径上的镜头切换与表演。

在 `cg-gate/<候选>.producer.json` 与 `<候选>.critic.json` 分别填写真实审阅人、分数和逐项状态及证据。保留 `audit` 摘要。按[复核流程](CG_STYLE_REFINEMENT_WORKFLOW.md)执行独立盲审。发色诊断非 PASS 时，双方都要记录光源与取样复核依据 `hair_note`，确有偏差则相关项判 FAIL。禁止代签。

```powershell
python tools/cg_gate.py $shot verify b cg-gate/b.png
python tools/export_cg_runtime_960.py "$shot/cg-gate/b.png" "$shot/approved-960.png"
```

示例用 `b`，按选稿同步替换为 `a`、`style` 或 `repair`。导出会重新核验账本、原图、母图、图板和两份审阅。归档与实装分开，获准实装后再运行 `python tools/check_project.py`。

## 生产指标

verify 成功后封存验收摘要。替换后按运行图 SHA-256 校验，不重新读取已被覆盖的原件。新增槽位的 installed 命令另加 --installed Textures/Items/实际文件名.png。使用 python tools/cg_gate.py $shot outcome b installed "归档与实装记录" 登记最终决定，已通过管线又被作者否决用 rejected，仅批准未实装用 approved。python tools/cg_gate.py . stats 统计首稿可用率、同轮至少一张可用比例、总请求与已实装数之比、已登记决定的否决率。局部校准单稿不混入双路首稿统计。未审或缺少反馈时报告样本数和空值。历史回归不计生产。
