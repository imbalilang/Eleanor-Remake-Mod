# CG Prompt Template v5

当前亲密 CG 强制依次执行五图仅换脸发、单独换装、原画幅换景、单独左右扩图至 16:9、单独校准画风。下文旧流程冲突处以本条为准。各阶段仅可用同一图 1 上一阶段通过稿，禁止联合派发、跳级或导出中间稿。退回已通过稿重做失败步骤，连续两次失败停止。超出预算必须先取得明确追加次数，常规重制指令不能代替追加授权。

亲密 CG 实际派发以[校验入口](CG_GATE.md)为准。只用预设任务码，旧提示词示例仅供选图和目检。图 1 独占姿态与透视，不能按剧情或旧稿增改手势。每次出图执行 compare，严格区偏移先回退或单独修复姿态。交付前由制作人完成逐项目检记录并通过 verify。

Status: active  
Contract: `docs/CG_STYLE_CONTRACT.md` / `docs/cg_style_contract.json`

## 逐镜记录

亲密 CG 日常生产使用[逐镜锁定与调用](CG_GATE.md)。开工余额由 shot.json 锁定，增量次数、附件、提示词与结果以 cg-gate 目录为准。下文的 cg_trial.py 四稿试验仅用于历史实验复现，不作为日常调用入口。

先填本镜授权上限、各阶段已用次数、剩余额度、同一问题连续失败次数、上次通过稿及不可改变的画面特征。每次发起前扣一次，返回后记录与前稿、原图的视觉比较和继续或停止理由。遵循[选图和止损规则](CG_STYLE_REFINEMENT_WORKFLOW.md#按原图分步替换与复核)。

每个镜头在已有的制作记录里保留以下信息。换模型、局修或换人接手时沿用同一记录，优先保留作者已确认的细节。完整提示词和定稿信息按[留档规则](CG_PROMPT_ARCHIVE_POLICY.md)保存。

| 字段 | 要写清的内容 |
|---|---|
| 身份与时机 | 事件 ID、镜头顺序、资源键、触发动作、分支和合流点、在场人物与服装阶段。按[人物画法](../Art/ART_REQUIREMENTS.md#人物画法)登记定稿脸、五官、发色和体型 |
| 本镜意图 | 焦点、主动动作与视线、机位和裁切、受力点、与上一镜的区别。亲密图按[亲密场景](../Art/SCENE_CG_STYLE.md#亲密场景)选取表现参照 |
| [亲密 CG 递进](../Art/SCENE_CG_STYLE.md#亲密-cg-递进) | 选图 1 前按分支写出上一镜 → 本镜 → 下一镜。列出至少两项可见变化、构图区别、删图会损失的情节及合流时的衣物与动作衔接 |
| 锁定与返修 | 选定底图、必须保留、明确不画、上一轮退回原因、本轮只改哪里。例如背面保留兔尾，不恢复横带 |
| [分步复核](CG_STYLE_REFINEMENT_WORKFLOW.md#按原图分步替换与复核) | 每轮一行，记原始图 1 路径及用途（实传图号或仅复核）、上次通过版 → 本版、唯一改动、对原图的关节与透视差异、对上版的意外变化、通过或回退版本。遮挡未核实处单列 |
| 参考及调用 | 各参考用途与次序、实际提示词、工具、返回模型及尺寸、质量参数、调用次数和可核实的费用。接口没给的信息标为未知 |
| 验收与交付 | 原生结构、960×540 整图、2 倍最近邻、与原图及同角色对照、分支可见性、结论、作者决定、母图及运行图哈希 |

上表用于制作和复查。提交给模型的提示词只取本轮可见的画面条件。普通镜头起稿使用[构图模板](../Art/PROMPT_TEMPLATES.md)，亲密镜头用下节。构图锁定后再使用转绘段落。

## 双人窗口独立起稿测试

《双人接吻》CG01 的隔离输入试验使用 `dual_night_fireworks/CG01-isolated`。图 1 手工标注站位、头部朝向、前后关系及肘腕落点，绘制无五官的色块图。图 2、3 分别用两人的高清立绘。图 4 用实装无人窗口。图 5 从《一起醒来》原比例采样不含五官的发束、布料与肤色。用 `pwsh -File tools/cg_reference_cards.ps1 <新目录>/layout.json` 生成参考卡。坐标见[本镜示例](../Art/harem-fireworks-2026-12-18/CG01-test02/inputs/layout.json)。新镜头须重新标注。起稿前核查卡片，不将旧稿原图附入请求。样本卡仅供参考，不改母图。

用 `tools/cg_blind.py` 的 live 和 --separate 对首稿分组审查，盲审结果放在批次内 blind 目录。按主图和运行图分别记录 sha256、preview_sha256。独立审核否决不能由制作者直接放行。本轮同时改变多个输入和提示词，结果只用于评价组合方案。

视觉复核按[独立盲审](../Art/qa/README.md)分离制作者与审核者。先留存首轮自检，再将匿名材料交给审核者。历史测试未通过时，不得用自检通过数代表正式可用率。

由制作方执行，作者只看通过的候选。当前登记了《双人接吻》CG01。新镜头在 [参考索引](../Art/cg_references.json) 单独登记角色、场景、构图来源、作者修正和提示词。不得复用其他章节的服装选择。

1. 在仓库根目录执行 `python tools/cg_trial.py Art/<新批次> --prepare dual_night_fireworks/CG01`。目视确认五张图的内容与顺序。保存的 plan.json 固定输入、摘要、提示词和次数。
2. 由 Codex 按 plan 的 paths 顺序传入五张图，每次独立调用内置 ImageGen，均使用原 prompt。四次到齐即停。原图按调用序号保存为 1.png 至 4.png。拦截和调用错误分别记 blocked 和 error，不补号。第三方或修复另记，不替代原结果。
3. 先看 960×540 游戏效果，再放大原图查脸和双手。按 window、eleanor、lydia、wardrobe、volume、arms、style、composition 检查窗口、两张脸、服饰、体积、手臂、画风、构图。任何疑点未排除就填入 failed。逐张写 review.json 的 evidence、source、sha256、reviewer 和 status（已核图为 reviewed）。已知费用填 cost，未知填 null。每次返修在 repairs 追加记录，最多两次。
4. 执行 `python tools/cg_trial.py Art/<新批次>`。首稿通过率为无失败项的已核首稿数除以预登记调用数。缺记录拒绝结算。脚本只校验文件和记录，视觉判定由审核者完成。同一人自检须标注，不能声称独立盲审。只交付有选择价值的通过稿，作者最终选用另记。

## 亲密镜头起稿

第一轮使用 OpenAI 内置 ImageGen。只有本镜头内置起稿明确被拦截，才按[备用流程](CG_STYLE_REFINEMENT_WORKFLOW.md#亲密镜头分阶段制作)尝试 Grok。内置稿通过验收后直接留档。需要返修时沿用选中底图。

按[五图分工](../Art/SCENE_CG_STYLE.md#亲密-cg-五图起稿)为每个新镜头选图。先看作者图库并主动检索《棕色尘埃2》，作者指定单图时以指定图为准。逐镜记录里写下图 1 的文件名或原始链接、角色与服装、动图时间码、选中理由、舍弃元素和与前一镜的区别。列出图 2–5 的正式文件路径和作者最新修正。核对实际附件顺序，五张图用于同一次起稿。

起稿前在本镜记录里补三行。把可见结果写进提示词，选稿时逐项对照。

- 图 1 在 16:9 下必须保住的机位、动作、前后遮挡，以及能证明机位的画面细节。
- 图 2 用哪张近角度定稿脸，图 3 和图 4 谁定服装，图 4 哪个旧动作会干扰这次构图。
- 分支独有的动作、服装状态和道具。改动其中一项后，重新判断这张图还能接在哪个时刻。

单人起稿可直接替换以下占位内容。图 1 只负责构图和动作，人物身份从图 2 开始。删去旧提示词中沿用图 1 人物或画风的语句。

```text
{{adult_character}} {{action_and_gaze}} in {{project_location}}.
Image 1 guides the camera, framing, weight, sightline and deliberate occlusion. Preserve {{what_makes_this_moment_compelling}}. The viewer can see {{visible_evidence_of_camera_height_and_overlap}}.
Image 2 defines {{character}}'s face, eye shape, hair and expression design.
Image 3 defines {{approved_body_proportions_and_matching_costume_details}}.
Image 4 establishes {{scene_continuity_supports_and_light}}. Use {{single_costume_source}} for {{exact_fastening_accessories_and_costume_state}}. Replace {{old_pose}} with the framing and gesture from Image 1.
Image 5 alone defines the rendering. Match its fine stepped contours, grouped highlights and 3–5 hard shading levels per material.
Keep {{author_corrections_and_intentional_crop}}. Leave {{offscreen_elements}} out of frame.
One original 16:9 scene, no text or UI.
```

双人镜头将图 2、3 分别绑定到两位角色，图 4 核对同框服装和环境。三人同框优先用含第三人的正式 CG 作图 4，在下段明确第三人的位置和身份。各人表情与视线服从本镜动作。

```text
Image 2 defines {{A}} at {{position_A}}. Image 3 defines {{B}} at {{position_B}}.
Image 4 establishes {{other_visible_cast_if_any}}, each costume, the supports and lighting. Keep {{distinct_features_per_person}} separate.
```

**局修和转绘**　选中的草稿另记为 `edit_target`。若工具把它放在附件首位，按本轮实际顺序重新标注底图、人物和画风参考，保留原五图记录。修脸用定稿脸，转绘用《一起醒来》，已锁定的姿势不再引入外部图重排。

**交给主笔**　选图后按分支列出每镜的触发动作、切图时机、画面已表达的内容和接下来的回应或选择。按[文案配合 CG](../Art/SCENE_CG_STYLE.md#文案配合-cg)一次处理整章。

## 亲密镜头精修

每轮重排附件，区分起稿图 1 原文件和本轮编辑底图。按人物、衣装、环境、画风的顺序只修未通过项。纠正人体或透视时用以下模板，填入实际附件编号。每轮出图后重新打开原文件对照。

```text
Edit Image 1 (last accepted version). Image 2 is the original pose and camera reference only.
Restore {{specific_joint_or_perspective_relationship}} using {{visible_landmarks_and_supports}} in Image 2.
Change only {{region}}. Preserve {{approved_identity_costume_contacts_framing_and_other_locked_details}} from Image 1.
Do not import the character, costume, setting or rendering of Image 2.
```

以下为核脸与画风校准示例。底图定内容，正式人物图定脸，画风母图只定画法。双人镜头分别用两张高清定稿立绘核脸，画风母图顺延至图 4。沿用已有表情时不额外指定笑容。

```text
Finish the existing 16:9 scene in Image 1. Keep {{camera_height_pose_visible_supports_and_omissions}}. Preserve its staging, light direction, costume state and framing.
Image 2 defines {{approved_adult_character_and_features_at_this_angle}}. Keep {{gaze_and_expression_per_person}}. Retain the pose in Image 1.
Correct only {{one_visible_problem_and_what_should_replace_it}}.
Image 3 defines rendering only. Match the fine stepped contours, grouped highlights and 3–5 clean cel tones per material. Remove stray speckles and compression noise. Preserve the scene and costumes of Image 1. Full bleed, no text or UI.
```

举例时可把“低机位”落实为床头板压低、天花板可见、视线向下。把“两个不同的人”落实为左侧埃莉诺抿嘴、绿瞳、黑蝴蝶结，右侧莉迪亚笑出声、琥珀眼、白领结和珍珠坠。具体服装和表情按本场定稿替换。

## 人物提示词

全项目沿用《少女当铺》的日式少女漫画人物画法。只写角色的成年身份和可观察的特征，不填具体岁数、年龄段、外表年龄或“御姐”类型词。为每位角色选自己的定稿脸。若旧构图图像带有错误脸型，先分离姿势参考，避免将旧脸一并带入。

埃莉诺露脸镜头可用以下描述，再补本场机位和表情。藏头镜头继续保留原裁切。

> Keep Eleanor the same adult woman as in her approved portrait. Match its Japanese shōjo manga facial design, clear green irises, gently curved upper lids, softly rounded cheeks and smoothly tapered jaw. Keep the reference spacing from eyes to nose and chin, with a tiny nose accent and a delicate mouth line. Express her mood through gaze, brows, eyelids and the corners of her mouth. Preserve her copper-orange side fringe and long waves.

## Fixed event style block

Use this block for event style conversion. For ending pages use the [ending template](../Art/PROMPT_TEMPLATES.md#d-结局-cg).

> Match the rendering of the sole CG style master, `Art/cg_style_master.png`. Match its contour weight, pixel steps, highlight clusters, and shading.
> Fine 1× pixel detail with hard pixel edges; do not force coarse 2×2/4×4 blocks.  
> 3–5 hard cel-shading steps per material; clean flat color fields.  
> Limited cohesive palette; no smooth gradients, no airbrush, no soft anti-aliasing, no photographic texture, no lens blur, no checkerboard dithering, no granular noise or stippling.  
> Preserve the established location and its practical lighting. Keep exterior views within the station structure, with framing beams or glazing where appropriate.
> Character rendering follows the project's pixel-character grammar: warm dark outline, broad hair locks, large layered eyes, readable accessories.  
> Preserve the source CG's composition, camera, character count, identity, pose, clothing silhouette, key props and scene layout.  
> Style conversion only; do not add, remove, crop or replace content.

## Content slots

- `{{CONTENT_MASTER}}`: source CG path for the event
- `{{SCENE_TYPE}}`: pawnshop_interior | commercial_alley | ration_store | scrapyard | hideout | other
- `{{SCENE_REFERENCE}}`: one location reference path
- `{{CHARACTER_IDENTITY_REFS}}`: one or more character portrait paths
- `{{CG_STYLE_MASTER}}`: `Art/cg_style_master.png`, the sole CG style master
- `{{PRESERVE_LIST}}`: explicit content-lock list for this CG
- `{{EXCLUDE_LIST}}`: intentional omissions and rejected details that must stay out
- `{{EDIT_REGION_AND_GOAL}}`: only the intended correction for this pass
- `{{OUTPUT_SIZE}}`:
  - Built-in OpenAI ImageGen requests 16:9. Use the [actual returned dimensions](CG_RUNTIME_EXPORT_STANDARD_2026-11-23.md#built-in-imagegen).
  - OpenAI API archives use **1536×864** masters with 62.5% Lanczos runtime export.
  - Grok fallback requests 1K 16:9 via the skill. The observed **1280×720** master exports at 75% Lanczos.
  - Hunyuan: native master **1024×576**; request 1K 16:9; runtime export 960×540 at 93.75% Lanczos
  - Optional display export: 1920×1080 by 2× nearest

## Reference order

Use this order for style conversion after the content master has been selected. For a new intimate shot, use the [five drafting references](#亲密镜头起稿).

1. source CG for the event
2. character identity portrait(s)
3. one location reference
4. `Art/cg_style_master.png`

## Model recipe (slot)

Record the actual tool, model if reported, reference order, dimensions, quality if reported, and cost per stage. Leave unknown values unset.

- First draft and refinement of intimate scenes use built-in OpenAI ImageGen. Request 16:9 and retain the native output.
- Only after an explicit block on that shot's built-in draft, Grok via OpenRouter can provide a fallback draft. Use `x-ai/grok-imagine-image-2.0`, 16:9, 1K, medium, one image, zero automatic retries. Record the trigger and return to built-in ImageGen for refinement.

## Post-generation geometry

- Design and approve at the provider-specific native master: OpenAI `1536×864`, Grok `1280×720`, Hunyuan `1024×576`
- For built-in ImageGen outputs of `1672×941` or `1671×941`, record the actual size and follow the [centered export](CG_RUNTIME_EXPORT_STANDARD_2026-11-23.md#built-in-imagegen).
- Runtime export `960×540` by deterministic Lanczos: OpenAI 62.5% (5/8), Grok 75% (3/4), Hunyuan 93.75% (15/16), lossless PNG
- Optional display export `1920×1080` by exact 2× nearest
- Runtime 960×540 must not be produced by generative re-grid
- Existing 1664×936 CGs are frozen; do not mix them into the new standard

The runtime export must be deterministic resampling, not a generative pass. The provider-specific native master is the approval artifact.

## QA output

Return exactly one:

- `PASS`
- `FAIL`
- `UNCERTAIN`

Content lock is checked before style. Numeric metrics are supporting evidence only.

## Stop rules

- One content master per run
- Use the sole CG style master for style calibration
- Verify three distinct scenes before a batch using a new recipe. Use existing evidence where available.
- No install without explicit approval

## Fixed Hair Color Block (v6)

HAIR COLOR LOCK: both Eleanor and Sophia use the same canonical copper-orange hair family: base #CC6A47, shadow #83344D, highlight #EEA175. Lighting may shift value, but the base hue must stay copper-orange. Do not generate golden-orange or dark brown-orange hair.

Apply this block only to Eleanor and Sophia when they are in the shot. Lydia has cool light brown hair, gently curving ends and amber eyes. Bind hair and accessories to each person individually. Avoid global recolouring.
