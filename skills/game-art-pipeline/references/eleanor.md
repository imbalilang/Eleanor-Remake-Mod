# Eleanor Story Expand 项目美术真源与执行速查（v3.0.0）

本项目所有硬资产路径、角色脸发锚点、**`outfit_masters` 全身服装真源立绘表**、空间站封顶世界观红线与画风母图均已固化在 `packs/eleanor_story_expand.json`。

开工前必跑 `python scripts/preflight_pack.py check --pack packs/eleanor_story_expand.json --chars <角色> --outfit <服装键> --scene <场地>`，并**亲眼读取全身服立绘**；Call 1 直接传入立绘真源裁片（**1 张立绘 > 100 字文本描述**），提示词控制在 **80–300 词英文正向描述，复杂镜头建议 120–300 词**。

---

## 一、核心避坑真源（血泪教训固化）

1. **真正高清对脸母图与全局九格表情对脸真源，绝不用半身 CG + 长文本替代**：
   - 埃莉诺全局脸部骨相锚点真源：**`Facial.png`**（`1254×1254`，3×3 像素表情母表，`build_qa_board.py --expr` 支持 `smile / neutral / serious / sad / flustered / teasing / dreamy / blush_pout / warm_smile`；非女仆/无耳坠场景自动裁取纯五官内框，绝不带入女仆头饰与耳坠）。**核心使用原则：`Facial.png` 仅用于锁死同一角色的骨相比例、发顶眼位、幼态年龄感与像素五官画法（`H2` 身份锚点），绝不把 CG 表情限制在九宫格已有的 9 种对话表情之内**——生成时选最接近张嘴/眉眼基线的单格作身份锚点，同时放手按剧情需要自由演绎高潮失神、咬唇泛泪、羞耻躲闪等更丰富的 CG 专属神态！
   - 埃莉诺全身/半身对脸母图：`Art/character-assets-2026-11-20/portrait_regeneration_2026-11-20/transparent_masters/eleanor1_transparent_master.png`（标准体型：`158cm / 47kg / 94-81-58-89 / 32E`）
   - 莉迪亚对脸母图：`Art/character-assets-2026-11-20/portrait_regeneration_2026-11-20/transparent_masters/lydia_date_transparent_master.png`
   - 埃莉诺双镂空菱形+独立小金水滴耳坠：`Art/archive/harem-fireworks-2026-12-23/CG01-earring-source.png`（《一起醒来》无耳坠/戒指——传服装母图前优先裁掉母图上的耳坠避免带入）
   - 埃莉诺发色基准：`#CC6A47`（亮 `#EEA175`，暗 `#83344D`），`check_hair_color.py` 核查色相偏差。
   - **禁止画风毒词、负向词清单与遮挡剥离**：严禁 `shojo-manga` 与长串 `NO skirt / NO ruffles` 粉色大象清单；淘汰魅魔御姐垂眼底图与大袖/斗篷/狐尾遮死脖肩的底图；结构塌陷严禁文字硬修。
   - **《一起醒来》(`love_night_stay`) 服装真源硬契约（`--outfit love_white_floral_bodysuit`）**：
     - 全身立绘母图：**`Art/eleanor-white-floral-bodysuit-2026-11-17/eleanor_white_floral_bodysuit_master_v1.png`** + **`Art/character-assets-2026-11-20/design_sheets/fullbody_outfits/eleanor/sleepwear_and_bunny/eleanor_love_line_white_floral_sleepwear_fresh_v3.png`**；
     - 真实版型：**一件式紧身挂脖高领白花蕾丝高叉连体衣（高叉 V 字三角连体底档）**——白色花边高领挂脖 → 紧贴胸腰的细腻半透明白纱与对称白花藤蔓 → 顺着腰胯两侧白花藤蔓利落收进高叉 V 字底档；
     - **Call 1 必直接传立绘真源图**（绝不靠“白色蕾丝睡衣”文字脑补）；CG01/CG02 系紧完整穿戴，CG03 扯开颈后系带让上领松脱滑落，但腰腹至高叉 V 字连体底档必须完整连贯可见。
2. **唯一官方事件 CG 画风母图固定为 `Art/cg_style_master.png`（《一起醒来》1280×720）**：
   - 线条标准：原生母图（OpenAI `1536×864` / **Grok `--resolution 1K` 原生 `1280×720`**）画 **1–1.5 px 清脆暖深棕轮廓线** + 3–5 阶干脆平涂 + 宽发束 + 哑光肤色；严禁二次裁切放大，严禁用 Grok `2K` 充当像素终稿；由 `tools/export_cg_runtime_960.py` 单次 Lanczos 导出 `960×540`。
   - 结局页另用 `Art/场景参考/CG参考1.png`。
3. **空间站封闭世界观红线（硬门禁）**：
   - 全部下层区外景顶部由**上层甲板钢梁、屋檐、管线桥架**完全封闭；
   - 《双人接吻》(`dual_night_fireworks`) 参照 `Art/场景参考/场景参考2.png` + CG02：封顶暗巷街角 + 左侧暖黄笼灯 + 远角公屏紫金微光；
   - 上层区外景参照 `Textures/Items/er_event_harem_lydia_date_cg.png`：封闭钢架玻璃顶拱廊；
   - 当铺空间狭窄。皮衣事件依照 shop_mat 在地面铺薄行军垫。避免新增床架或扩大空间。
4. **角色体型与服装物理逻辑**：
   - 莉迪亚胸围自然比埃莉诺**大一个罩杯**；
   - 只有确立佩戴臂环的服装才画金色臂环，位置在上臂。《黄金体验》使用深红礼服、裸颈与金色耳坠，按 eleanor_gala 核对。
   - 莉迪亚粉红刺绣立领 + 半透明绣花薄纱解开时须向左右自然垂落并连回抹胸外沿；双人礼服保持连贯裙身与合规覆盖。

---

## 实装连戏

按项目 Art/cg-chapters 和实际播放分支检查相邻图。服装资料中引用其他 CG 的脸部切片不作为身份来源。以定稿立绘或统一表情为准。

## 项目派发

从仓库根目录执行 tools/cg_gate.py。参数和资产锁定以 docs/CG_GATE.md 为准。采用资产包内 provider_policy.routes，禁止各自硬编码另一路由。单次 POST 小于 16 MB。角色五官来源仅用立绘和统一表情，其他 CG 用作场景、画法与连续性对照。皮衣事件用 revolution_jacket，黄金体验用 eleanor_gala。服装随章节指定，首饰按线路与作者确认记录处理。


  - `python tools/export_cg_runtime_960.py <母图> <运行图960>`
  - `python tools/check_pixel_style.py <运行图960> --compare-current`
  - `python tools/check_hair_color.py --json <运行图960>`
  - 获准实装写入 `Textures/Items/` 后运行 `python tools/check_project.py`。
