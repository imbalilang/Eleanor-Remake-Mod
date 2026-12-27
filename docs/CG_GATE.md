# 亲密 CG 派发与验收 · v2.9.2

从项目根目录运行 [cg_gate.py](../tools/cg_gate.py)。[资产包](../skills/game-art-pipeline/packs/eleanor_story_expand.json)管理真源与并发组合，[模板](CG_PROMPT_TEMPLATE.md)说明参考分工。只有 `dispatch` 会调用付费接口。候选目录与 `Textures` 分开，旧账本只读，2.6 在历史输入仍可校验时可 verify 与导出。

## 准备镜头

使用 Python 3.11、Pillow、项目质检依赖和本机 DWPose 权重。真实派发另需 Node 20+、本机 `openrouter-image-gen` 和它支持的凭据。密钥不进项目文件。选好图 1 后先裁到 16:9。新建独立目录，放入预裁原图与 `shot.json`。以下为字段示例，裁框须按本镜目检填写。

```json
{
  "event": "example",
  "slot": "02",
  "mode": "new",
  "campaign": "example-02-first",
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
- `direction` 只写本镜环境、光向与表情。门禁补全参考分工，整段须为 80–130 个英文词。常规组合为 OpenAI GPT Image 2.6 Flare 与 Grok 1K。资产包 `alternate_outfits` 中的高叉服装或显式 `alternate: true` 的镜头使用 Seedream 5.5 1.5K 与 Grok 1K，预先决定组合。

## 任务和批次

- 同一任务用固定 event、slot、campaign 三个非空字符串。每路从其原始构图追踪到终稿。可选 pose_b 与 cast_b，后者是按 cast 顺序给出的 B 路脸框数组。姿态图必须预裁，不变形拉伸。刻意倾斜写 tilt_reason，不能豁免人数和脸高。
- new 为新增。redesign 重制须标明 original 正式资源及 original_boxes 原脸框数组。旧图只参加竞稿，检查解码后像素。calibration 校准须提供同一份 original 与 pose、英文 target 以及 edit_boxes 可修改框数组，单次内置生图。重制和校准必填 chapter_prev，纳入同分支相邻镜头并排除本镜。确无邻镜时用 standalone_reason 写明原因。
- 局部校准使用 dispatch draft 返回的原样参数调用一次内置工具，以 finish <生成文件路径> 登记，失败用 finish error。手工回填仅用于这个通道。查看目标区与保护区的平均绝对色差，核对是否改动了不应变化的脸、手、轮廓、衣饰或光影。保护区漂移必须单独说明，无法接受时停稿。

## 锁图与派发

```powershell
$shot = 'Art/当前镜头'
python tools/cg_gate.py $shot lock
python tools/cg_gate.py $shot preview draft
```

`lock` 运行资产包预检、服装归属校验和景别实测。在 `cg-gate` 查看实际身份、服装和可选光影切片。目检顺序、裁框和完整提示。`preview` 给出一次性令牌，重新检查附件和请求体积，单路必须小于 16 MB。预览失败不扣费。已锁定输入有误时保留该轮记录并重新锁定修正后的方案。

```powershell
python tools/cg_gate.py $shot dispatch draft <预览令牌>
# 完成匿名 judge.json 后再执行 elect。根据返回的胜者选择 compare 参数。
python tools/cg_gate.py $shot elect 9.0
python tools/cg_gate.py $shot compare b
```

`dispatch draft` 只调用一次，内部并发发出两路请求，各 1 张、零重试。`a` 是 OpenAI 或 Seedream，`b` 是 Grok。图 1 可分别指定，其他参考和提示共用。请求先独占登记，每路独立回执。对成功稿自动运行 `--triage`，一路失败保留另一路。失败回执不计有效出图，不自动追加费用。两路都不合格先复盘图 1。不要换目录重放同一请求。

先将 views.png、立绘及表情真源、同景别标尺、任务与连续性要求交给评审。勿交出映射、模型、旧评分或文件名。填写 judge.json 的 reviewer、best（匿名编号）、reason、各视图 face、composition、usable（首稿无需再生成即可采用时为 true）。新增有可取胜稿用 USABLE，重制明确提升用 GENUINE_UPGRADE，校准完成目标用 TARGET_FIXED。elect 校验编号及选稿至少 8 分，返回真实分支。仅有修补价值时可将 usable 标为 false，并填写 repairable 和具体原因。compare 输出绑定原图、双板、脸板、像素和两份独立审阅表。

原图胜出、持平或双败时填真实评价并运行 python tools/cg_gate.py $shot stop "原因"。旧轮停止后允许更换构图再开一个目录，保持同一任务号。每条候选路线含首稿最多 3 次，任务最多两轮共 6 次请求，失败另记。全局登记位于 Art/.cg-campaigns/requests.sqlite3，禁止删除、改号或改目录重抽。

## 可选修正

每种最多一次，仍用 `preview <步骤>` 后再 `dispatch <步骤> <预览令牌>`。两处及以上结构问题回到选图，禁用连续补丁。

- `style` 用选中稿和 `Art/cg_style_master.png` 校准一次 Grok 1K，已达标可跳过。随后 `compare style`。
- `repair` 仅处理终审发现的一处手或肩线瑕疵。先检查安全方形区域，填写镜头目录的 `repair.json`。`parent` 为已审的入选稿或 `style`，`audit` 取对应 `compare` 返回的摘要。`tile` 是原图的像素 x、y、边长。`mask` 是相对方块的像素左、上、右、下。确认方块仅含安全局部后填 `sfw`。只传核对过的方块给 OpenAI，原位羽化，蒙版面积最多 5%。先看 patch-zoom.png，核实指节、方向与蒙版，执行 python tools/cg_gate.py $shot merge "局部复核证据" 后再跑 compare repair。

```json
{"parent":"b","audit":"替换为本次摘要","defects":1,"area":"hand","evidence":"填写局部证据","sfw":true,"tile":[60,100,256],"mask":[40,50,164,180]}
```

## 复评与预览

`compare` 核对硬性结构、取景、原图与图板，报告 `diagnostics`。五项像素测量必须齐全。角色身份、表情、人体、服装、空间、表演和连续性等所有人工检查仍须双方独立通过，每人至少 7.8 分。G5 始终由视觉审核决定。

| 像素结果 | 双方各自需填写 |
| --- | --- |
| 5/5 AUTO | 免像素例外说明，保留 G5 证据 |
| 4/5 REVIEW | 在 `pixel_notes` 中按超界指标名记录实测结果、对应区域及判断依据 |
| 3/5 及以下 DEEP_REVIEW | 逐项填写 `pixel_notes`，另用 `benchmark_note` 记录与画风母图和同景别标尺在 960 下的对比 |

发色优先看色相，结合明暗和饱和度，保留中性光诊断。非 PASS 或缺少可靠的发色遮罩时两人分别在 `hair_note` 记录光源、发束取样和结论。详见[发色标准](CG_STYLE_CONTRACT.md#hair-colour-qa-gate-2026-11-23)。真实偏色、人体错误或无法判定均不得签 PASS。

```powershell
python tools/cg_gate.py $shot compare b
python tools/cg_gate.py $shot author-preview b
python tools/cg_gate.py $shot reassess b "校准后脸部过暗，回查原稿在实装尺寸下的脸部与光向"
```

- `author-preview` 只读返回带 AUTHOR_PREVIEW_ONLY 状态的 960 审阅图路径与诊断。先执行 compare。预览不代表验收、归档、实装或发布。
- 原稿已入选且初判可直接采用时，校准后仍可对原稿独立走 compare 和 verify。初判只能修补、已停轮或确需重新评级时，用 `reassess` 加理由另起复评。只对入选稿或其校准、局修结果开放，不能换掉匿名胜者或更改原稿。保留原始评分、两轮六次限额与首稿统计。
- 在返回的 `cg-reviews/<候选>/` 中两人分别填写新表，保留原摘要与 `reassessment`，各自用 `reconsideration` 对原问题给出复查结论。禁止照搬原评分或代签。签完仍须走同一 verify 和导出，复评不能恢复付费调用。停轮后补做的板和决定另存至 cg-reviews，既有账本只读。v2.6 沿用历史规则。

## 终审与交付

在 `cg-gate/<候选>.producer.json` 与 `<候选>.critic.json` 分别填写真实审阅人、分数和逐项状态及证据。保留 `audit` 摘要。按[复核流程](CG_STYLE_REFINEMENT_WORKFLOW.md)执行独立盲审。发色诊断非 PASS 时，双方都要记录光源与取样复核依据 `hair_note`，确有偏差则相关项判 FAIL。禁止代签。

```powershell
python tools/cg_gate.py $shot verify b cg-gate/b.png
python tools/export_cg_runtime_960.py "$shot/cg-gate/b.png" "$shot/approved-960.png"
```

示例用 `b`，按选稿同步替换为 `a`、`style` 或 `repair`。导出会重新核验账本、原图、母图、图板和两份审阅。归档与实装分开，获准实装后再运行 `python tools/check_project.py`。

## 生产指标

verify 成功后封存验收摘要。替换后按运行图 SHA-256 校验，不重新读取已被覆盖的原件。新增槽位的 installed 命令另加 --installed Textures/Items/实际文件名.png。使用 python tools/cg_gate.py $shot outcome b installed "归档与实装记录" 登记最终决定，已通过管线又被作者否决用 rejected，仅批准未实装用 approved。python tools/cg_gate.py . stats 统计首稿可用率、同轮至少一张可用比例、总请求与已实装数之比、已登记决定的否决率。局部校准单稿不混入双路首稿统计。未审或缺少反馈时报告样本数和空值。历史回归不计生产。
