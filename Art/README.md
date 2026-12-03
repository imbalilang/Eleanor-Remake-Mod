# 项目美术入口（v1.56）

最后更新：2026-12-03

## 现行规范与总表

- [美术需求与提示词规范](ART_REQUIREMENTS.md)：画像、表情差分（288×212 常规 + 1470×1070 高清）、CG、物品的制作与验收规范。
- [可复用提示词](PROMPT_TEMPLATES.md)：新画像、服装修改、表情、CG、物品与离线导出模板。
- [非结局 CG 美术规范](SCENE_CG_STYLE.md)：角色面部/身材一致性、光线、场景连续性与镜头约束。
- [CG Style Contract v5](../docs/CG_STYLE_CONTRACT.md) 与 [CG 运行图导出标准](../docs/CG_RUNTIME_EXPORT_STANDARD_2026-11-23.md)：像素 CG 画风合同与 960×540 无损导出规格。
- [CG 地点与投放规划](../docs/CG_LOCATION_AND_PLACEMENT_PLAN.md) 与 [现行 CG 排期与实装总表](../docs/CG_CURRENT_PLAN.md)：售卖亭空间硬约束与 4 路线 × 9 格 = 36 张已实装 CG 清单。
- [v1.56 运行美术资源登记](../docs/美术资源登记_1.56_2026-12-03.json)：`Textures/Items/`（154 PNG）与 `PortraitsHD/`（115 PNG）逐文件尺寸与 SHA-256 清单。
- [美术管线验证](美术管线验证.md)：生图模型与中转接入的验证过程、结论与更正。
- [原作者算法原文](图片生成提示词.txt)与[完整验证记录](author-pipeline-validation-2026-11-10/README.md)：B/detail 已逐像素复现，含边界检查与项目对照。

## 当前运行资产概览（v1.56）

- **`Textures/Items/`（154 张 PNG）**：21 张基础立绘（288×212）+ 94 张表情差分（288×212）+ 36 张事件与结局 CG（统一 960×540 像素 PNG）+ 3 张物品图标（64×64）。
- **`PortraitsHD/`（115 张 1470×1070 高清源图 + `index.csv`）**：21 张基础立绘 + 94 张表情差分；打包与部署时由 `tools/pack_hd_portraits.py` 自动将 94 张表情无损裁切为增量 patch，游戏内按「画像类型」（Auto / 低清晰度 / 高清晰度）实时切换。
- **场景参考**：仓库根 `场景参考/`（5 张 960×540 原作场景参考）与 `Art/game-scene-reference-2026-11-23/`（含 1920×1080 参照与接触表）。

## 历史交付与定稿档案

以下日期目录保存对应阶段的高清母图、对比图与交付记录，供后续重绘或微调追溯；运行期最终状态以 `Textures/Items/`、`PortraitsHD/` 与 [v1.56 美术资源登记](../docs/美术资源登记_1.56_2026-12-03.json) 为准。

- [Eleanor 表情与侍从 CG 早期交付](expressions-and-endings-2026-11-10/ART_DELIVERY.md) · [表情下巴覆盖修复](expression-chin-fix-2026-11-10/ART_DELIVERY.md) · [表情眼部核对](expression-eye-audit-2026-11-11/AUDIT.md) · [通用表情扩充](expression-expansion-2026-11-14/ART_DELIVERY.md)（后续已于 1.46/1.53/1.56 完成多轮高清与面部校准）
- [Lydia 定稿与约会服](lydia-style-fusion-2026-11-10/README.md) · [Lydia 表情交付](lydia-expressions-2026-11-10/ART_DELIVERY.md)
- [索菲娅阮·梅常服与居家针织私服定稿](sophia-ruan-mei-home-2026-11-13/ART_DELIVERY.md) · [索菲娅头部重绘与尺寸对齐](sophia-scale-2026-11-14/head-study/ART_DELIVERY.md) · 早期探索（[白金礼装](sophia-white-gold-redesign-2026-11-13/ART_DELIVERY.md) / [三案对照](sophia-three-directions-2026-11-13/ART_DELIVERY.md) / [欧式深青](sophia-european-teal-2026-11-13/ART_DELIVERY.md)）
- [革命军黑色战术服母图](revolution-route-2026-11-10/ART_DELIVERY.md) · [白裙私服母图](love-intimate-outfit-2026-11-13/ART_DELIVERY.md) · [婚礼 CG 母图](love-ending-2026-11-13/ART_DELIVERY.md) · [0.89 像素结局 CG](route-endings-pixel-2026-11-11/ART_DELIVERY.md) · [早期后宫 CG 候选](harem-ending-2026-11-10/ART_DELIVERY.md)

涉及 BOX 近似、固定限色或旧像素重绘的历史方法均已退役，不覆盖当前规范。
