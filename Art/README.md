# 项目美术入口

**人物造型**　立绘、表情和 CG 统一按[《少女当铺》人物画法](ART_REQUIREMENTS.md#人物画法)核对五官和神态。绘图用角色定稿脸，省略具体年龄。

**CG 开工先读**　[事件与结局的参考分工](SCENE_CG_STYLE.md#参考图分工) · [亲密场景与保留决定](SCENE_CG_STYLE.md#亲密场景) · [逐镜记录](../docs/CG_PROMPT_TEMPLATE.md#逐镜记录) · [起稿、画风校准与验收](../docs/CG_STYLE_REFINEMENT_WORKFLOW.md)

亲密新镜头走 [v3.0.0 一体化双模型起稿](../docs/CG_GATE.md)。按[图 1 选取规范](CG_REFERENCE_SELECTION.md)联查 R18Hub、作者图库、画集和《棕色尘埃2》，为每路选一张主构图，用定稿脸发、完整服装和可选场景光影切片并发起稿，选图后再安排整章文案。常规及亲密事件共用《一起醒来》的细像素画风。结局按原作 `CG参考1.png` 处理。查阅下方历史批次时，按当前章节和最新选稿区分保留原图与追加镜头。

## 历史批次

**2026-12-13**　[正式资源清单](approved-assets-2026-12-13/README.md) · [38 个 PNG 与 SHA-256](approved-assets-2026-12-13/approved.json) · [核验脚本](approved-assets-2026-12-13/verify.py)

《黄金体验》《红心 Kiss》和 18 组常规、高清差分已写入项目。三阶段橱窗奖励共用原铭牌。《兔女郎 Play》《坐在窗沿》《双人接吻》《皮衣 Play》《出发前夜》均保留 1.61 原图。

历史对照　[试作 04 归档](review-pass-04-2026-12-13/README.md)

历史对照　[试作 03 对比页](review-pass-03-2026-12-13/index.html) · [兔女郎坐姿调整](review-pass-03-2026-12-13/proof/revision.png) · [取舍与校验](review-pass-03-2026-12-13/README.md)　《皮衣 Play》《出发前夜》确定保留 1.61 原图。两轮重绘均已退出候选。

历史对照　[试作 02 对比页](review-pass-02-2026-12-13/index.html) · [手部和画风对照](review-pass-02-2026-12-13/proof/revisions.png) · [取舍与校验](review-pass-02-2026-12-13/README.md)　《坐在窗沿》《双人接吻》保留原图，两处构图意图已记入[非结局 CG 规范](SCENE_CG_STYLE.md)。

2026-12-12 · [1.61 发布基线审阅台](runtime-audit-1.61-2026-12-12/index.html) · [接管报告与返修顺序](runtime-audit-1.61-2026-12-12/README.md) · [1.61 文件登记](runtime-audit-1.61-2026-12-12/inventory.json)

[2026-12-13 美术试作 01](review-pass-01-2026-12-13/index.html) · [改稿说明与对照图](review-pass-01-2026-12-13/README.md)　候选单独保存，1.61 运行基线保持不变。

## 现行规范与总表

- [美术需求与提示词规范](ART_REQUIREMENTS.md)：画像、表情差分（288×212 常规 + 1470×1070 高清）、CG、物品的制作与验收规范。
- [可复用提示词](PROMPT_TEMPLATES.md)：新画像、服装修改、表情、CG、物品与离线导出模板。
- [非结局 CG 美术规范](SCENE_CG_STYLE.md)：角色面部/身材一致性、光线、场景连续性与镜头约束。
- [CG Style Contract v5](../docs/CG_STYLE_CONTRACT.md) 与 [CG 运行图导出标准](../docs/CG_RUNTIME_EXPORT_STANDARD_2026-11-23.md)：像素 CG 画风合同与 960×540 无损导出规格。
- [CG 地点与投放规划](../docs/CG_LOCATION_AND_PLACEMENT_PLAN.md) 与 [现行 CG 排期与实装总表](../docs/CG_CURRENT_PLAN.md)涵盖售卖亭空间、四路线共 36 个章节格位及多图章节。
- [1.61 资源校验](runtime-audit-1.61-2026-12-12/inventory.py)与[对白表情检查](runtime-audit-1.61-2026-12-12/probe_cues.ps1)可复查发布包、高清差分、CG 绑定和 16 场对白。运行方法见接管报告。
- [美术管线验证](美术管线验证.md)：生图模型与中转接入的验证过程、结论与更正。
- [原作者算法原文](图片生成提示词.txt)与[完整验证记录](author-pipeline-validation-2026-11-10/README.md)：B/detail 已逐像素复现，含边界检查与项目对照。

## 项目正式资源

- **`Textures/Items/` 共 120 张 PNG**，包括 21 张基础立绘和 60 张表情（288×212）、32 张事件和 4 张结局 CG（960×540）、3 张物品图标（64×64）。
- **`PortraitsHD/` 共 81 张 1470×1070 高清源图**，包括 21 张基础立绘、60 张表情，另有 `index.csv`。打包时 `tools/pack_hd_portraits.py` 将表情无损裁为变化区域。游戏支持自动、低清晰度和高清晰度三种设置。
- [发布封面](../preview.png)单列为 768×768。场景与构图另见 [Art/场景参考](场景参考/) 和 [环境参考与接触表](environment-reference-audit-2026-11-18/README.md)。

## 历史交付与定稿档案

以下目录保存各阶段的母图、对比图与交付记录。[1.56 美术资源登记](../docs/美术资源登记_1.56_2026-12-03.json)用于版本比较。[1.58](../docs/archive/releases/RELEASE_1.58.md) 已精简表情，旧登记中的 94 张差分不能作为当前补图清单。

- [Eleanor 表情与侍从 CG 早期交付](expressions-and-endings-2026-11-10/ART_DELIVERY.md) · [表情下巴覆盖修复](expression-chin-fix-2026-11-10/ART_DELIVERY.md) · [表情眼部核对](expression-eye-audit-2026-11-11/AUDIT.md) · [通用表情扩充](expression-expansion-2026-11-14/ART_DELIVERY.md)（后续已于 1.46/1.53/1.56 完成多轮高清与面部校准）
- [Lydia 定稿与约会服](lydia-style-fusion-2026-11-10/README.md) · [Lydia 表情交付](lydia-expressions-2026-11-10/ART_DELIVERY.md)
- [索菲娅阮·梅常服与居家针织私服定稿](sophia-ruan-mei-home-2026-11-13/ART_DELIVERY.md) · [索菲娅头部重绘与尺寸对齐](sophia-scale-2026-11-14/head-study/ART_DELIVERY.md) · 早期探索（[白金礼装](sophia-white-gold-redesign-2026-11-13/ART_DELIVERY.md) / [三案对照](sophia-three-directions-2026-11-13/ART_DELIVERY.md) / [欧式深青](sophia-european-teal-2026-11-13/ART_DELIVERY.md)）
- [革命军黑色战术服母图](revolution-route-2026-11-10/ART_DELIVERY.md) · [白裙私服母图](love-intimate-outfit-2026-11-13/ART_DELIVERY.md) · [婚礼 CG 母图](love-ending-2026-11-13/ART_DELIVERY.md) · [0.89 像素结局 CG](route-endings-pixel-2026-11-11/ART_DELIVERY.md) · [早期后宫 CG 候选](harem-ending-2026-11-10/ART_DELIVERY.md)

涉及 BOX 近似、固定限色或旧像素重绘的历史方法均已退役，不覆盖当前规范。
