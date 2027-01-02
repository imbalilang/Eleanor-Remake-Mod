# v3.0.0 起稿与复核

由项目 tools/cg_recipe.py 生成真实请求。用 direction 写本镜的构图与支点、表演、服饰和场景。完整英文提示 80–300 词。明确取景边界与可见的人物连接，保留原构图中有情绪表现力的细节。局部校准用 target 指定变化，不改其他内容。禁止复制示例作正式请求。

**Refs (3–4 focused authorities per route):**
- `Image 1 = Vetted 2D Anime Pose/Camera Guide`. For Eleanor new or redesigned shots follow Art/CG_REFERENCE_SELECTION.md and run ref-scout, visual review and ref-check before lock. Use one verified 16:9 crop per composition. Target 14% face height for solo close shots (minimum 13%), 9.5% each for duo or full body. Follow project exceptions for wide and headless POV. Record intentional tilt. Use the installed CG for comparison. Only a verified accessory detail or a face-free lighting crop may enter the reference sheets.
- `Image 2 = Char Face/Hair/Style Master` (`Facial.png` cell or approved HD portrait only)
- `Image 3 = Clean Full-Body Outfit Master` (`outfit_masters`, head & unwanted jewelry cropped off)
- *(Optional `Image 4` = Pure face-free lighting/environment swatch)*

> **NovelAI V5 / V4.5 路线提示词隔离**：当项目 `provider_policy.routes` 或无审查 CG 路线走 `novelai-image-gen`（`~/.agents/skills/novelai-image-gen/SKILL.md`）时，**严禁把上述 OpenRouter `Image 1 / Image 2` 长文直接发给 NovelAI**；须按 `novelai-image-gen/references/prompt-hybrid-guide.md` 拆为精炼 `base_caption` + 分角色 `char_captions`（含反串色 `neg_caption`）+ `::` 正负数值加权，并用 `--char-ref` + 暗景成品 `--style-ref`（禁用白底立绘当 style 参考），提交前经 `audit_nai_prompt.py` 预检。

## 首稿匿名选稿

Eleanor 的 cold-v1 先给独立审阅者 cold/ 目录。每张图先看 960 整体，再依 facts.json 看逐人立绘、服装与同路径画面。不要提供制作者的目标、提示、旧分、选票、模型或修改前后的对应关系。按每个视图填写 observations.json，证据写具体部位、画面关系和依据。合理遮挡不补画，也不猜测画外结构。CLEAR 表示未见问题，LOCAL 仅用于一个可定位的修补点，FAIL 表示可见失败，UNCERTAIN 表示有待核实。未填完不得进入打分。先核实存疑，保留无法解决的问题。

封存后才开放 judge.json。此时评审可看 views.png、身份真源、同级标尺、任务与连续性要求。逐图描述人脸与构图并给出首稿是否可用。重点判断是否值得保留，是否自然、有角色辨识度，构图能否承载剧情。先锁定编号再核对现役。新镜头达到要求用 USABLE，重制明确胜出现役用 GENUINE_UPGRADE，局部修改达到目标且保护区保持稳定用 TARGET_FIXED。持平、双败或原图获胜时记录原因并 stop。用 judge.json 的字段返回，禁止读取隐藏映射与历史评分。

每个视图单独给出 score、defects、verdict。除原图 ORIGINAL、持平 SIDEGRADE 或失败 REJECT 外，候选按模式选择 USABLE、GENUINE_UPGRADE、TARGET_FIXED。先逐张独立记录，再给 best。禁止给递补候选事后补分。重制按 vs_original 逐项写出身份、表情、构图、服饰、空间、画风相对现役的变化与证据。候选至少一项提升，其他五项不得退步或存疑。

## 终审

主审与独立评审各填一份。定向校准若有 protected_regions，按对照图逐人、逐细节核实修改目标与意外变化。差异图的亮度只提示复看位置。评审只看必要视觉材料、镜头任务、资产与连续性要求。不可见或合理遮挡的部分不臆测。检查同景别对照，避免用近景脸高要求全身镜头。手部使用局部放大与原图复核，置信度不足时写出不确定项。

- G1（商业美感、活人抓拍感与场景情绪）：与同分辨率标尺 CG 对比，整体构图、光影氛围、神态鲜活度、亲密/剧情张力是否达到上线水准？重点核查：① 是否退化为僵直摆拍的素体人偶感或与场景情绪严重不符；② 人物与承托物（枕头/床垫/水面/墙面）是否自然融景；③ 视距是否拉得过远削弱情绪张力？【豁免：大近景/半身裁切把下身或手裁出画外、双人近景构图，不扣分】
- G2（可见解剖、多人体型与 4× 逐指硬伤）：必看体检板与底部 **4× 放大手部**，只查玩家一眼可见的显性硬伤——① 断颈/头诡异贴胸/扭断；② 同一景深下肢体粗细严重失调（如压在下方的腿粗过头宽）、双人场景胸围/身高比例明显违背设定（如设定右大左小却画成左大右小）；③ 侧身人马式拉长腰臀或双腿明显扭曲错位；④ **4× 放大下清晰完全露出的手存在明显缺指（4指）/多指（6指）/反拇指/断腕**。【明确豁免：高领/项圈/长发自然遮颈肩、水面/被褥/长裙自然盖腿膝、画框边缘裁切手脚、手被脸颊/衣物/另一人自然半遮、近景广角正常近大远小——只要可见段走向自然无脱臼，一律 PASS】
- G3（空间 3D 透视与物理承重自洽 · 结合顶部客观读数先实测后判）：结合板顶 `BG_HORIZON / BG_VERT` 客观读数写出两项实测：① 背景建筑直线（窗框/床头板/柜体/工作台/地砖）的倾角及高度关系，与前景人物/床垫的机位高度、重力主轴是否统一（严禁背景斜倾 8°–15° 而双腿 0° 垂直撕裂，或 0° 平视高工作台背后强拼铺地薄垫造成“床垫高过桌子”的透视错位）；② 若可见双手撑床，双手落点是否均位于躯干前方合理纵深（严禁一手在膝前另一手反伸臀后巨枕剪刀叉）；③ 封闭空间站世界观（无星空/露天）是否统一。【豁免：背景与人物同步倾斜的整体俯拍/斜拍，或帷幕/纯枕被无建筑直线背景，判 PASS】
- G4（服装真源大类、核心结构件与角色骨相）：可见服装版型大类、核心结构件（如连体衣非裙摆、无高开衩不切开衩、规定必有的半透明薄纱/挂脖高领不可莫名消失或改成普通吊带、禁戴耳饰不可出现）及角色骨相辨识度是否符合设定？画外或自然遮挡部件不计错。
- G5（960×540 运行态画风统一）：对照同分辨率 `PEER_BENCHMARK_960`，是否属于同一套暖棕线稿日系像素/赛璐璐画风？【判 FAIL：明显糊斑、脏噪点贴图、生硬外轮廓锯齿/粗黑线团块、拼缝残影或写实 3D 油光；豁免：960×540 下采样正常柔化、暖灯柔光与半透薄纱/皮衣质感】

校准或局修按 comparisons 逐个底图检查 identity、expression、anatomy、composition、costume、rendering、performance。每项填 BETTER、SAME、WORSE 或 UNCERTAIN 并给出依据。目标须更好，其他项不得退步，证据不足不得放行。连播按 playback.paths 分别检查，用 playback_note 说明切换和关键差异。

独立填写 identity、expression 和 costume、props、space、light、performance，每项给出可复查的部位或跨镜差异。表单内嵌 G1–G5 规范与 `soft_notes`（硬伤与软观察严格分层：仅肉眼可举证的显性冲突才判 FAIL/UNCERTAIN；主观构图偏好、合理近景少露边缘背景等非阻断体感一律写入 `soft_notes`，最多 2 条，代码保证绝不阻断 PASS）。局部校准还须逐项说明 target 和 protected，查看 edit_mae、protected_mae 和变化范围。全部 PASS 且双方各自总分至少 7.8 才能通过，任一角色失真或表演不自然均可单独否决。实际结构见项目 tools/cg_review.py。

核对 diagnostics。像素测量缺项停止。每个越界指标写入 pixel_notes，两项及以上另填 benchmark_note，对比母图和同级标尺。发色提示用 hair_note 独立复核场景光源及取样。复评表用 reconsideration 回答原疑点。作者预览用 author-preview，正式交付前通过 verify。
