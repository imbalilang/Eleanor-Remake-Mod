# 现行 CG 排期与实装总表（v1.65）

2026-12-13 · [正式资源变更](../Art/approved-assets-2026-12-13/README.md) · [1.61 美术接管报告](../Art/runtime-audit-1.61-2026-12-12/README.md) · [逐图审阅台](../Art/runtime-audit-1.61-2026-12-12/index.html)

真源对照：仓库根 `CG规划.xlsx`、`Content/CG章节/E*.md`、`src/ChapterVisits.cs`、`src/EndingPages.cs`、`Textures/Items/*.png`

> 当前已实装 **4 条路线共 38 个场景、64 格 CG**（恋爱 16 / 侍从 16 / 后宫 16 / 革命军 16，含 2 场双图章节和 12 场三图章节，四线 4×4 相册全满收官）。运行纹理均为 960×540 无损 PNG，最近邻显示。
> 地点、站位与投放硬约束见 [CG_LOCATION_AND_PLACEMENT_PLAN.md](CG_LOCATION_AND_PLACEMENT_PLAN.md)；未来增量候选池见 [CG_CANDIDATES_BY_ROUTE.md](CG_CANDIDATES_BY_ROUTE.md)。

## 一、四路线实装总表（38 / 38 场景已实装）

游戏内按 Esc，在设置按钮下方选择「埃莉诺相册」。每条路线以 4×4 网格显示，每张图单独解锁、计数和回看。下表按场景编号，列出各场景首图。多图场景在相册中按剧情顺序连续排列，标题附加 01、02、03。新增 CG 时同步更新 [相册条目](../src/CgAlbum.cs) 并运行 [相册检查](../tools/test_cg_album.ps1)。收藏以运行纹理键保存在 MOD 数据目录的 `cg_album.txt` 中，跨存档共享。若只重绘原图，请沿用原键以保留解锁记录。

> 接入方式说明：**独立章节（25 场）**由 `Content/CG章节/E*.md` + `tools/build_cg_chapters.py` 编译到 `src/ChapterScripts.g.cs` 并由 `src/ChapterVisits.cs` 调度（1.55 起含四语文本与 CG 后对白/选择）；**内嵌主线/结局（13 场）**直接挂在各路线主线场景或独立结局页。

### 1. 恋爱线（E1《回家》 · 9 场 / 16 格）

| 序号 | 场景名 | 场景 ID | 接入方式 | 运行纹理（`Textures/Items/`，960×540） |
|---:|---|---|---|---|
| 1 | 看书害羞 | `love_night_book` | 独立章节（夜间） | `er_event_love_book_cg.png` |
| 2 | 索菲娅做饭 | `love_a2_01` | 内嵌主线（`LoveStory`） | `er_event_love_water_cut_cg.png` |
| 3 | 壁咚 | `love_trade_wall` | 独立章节（营业交易） | `er_event_love_wall_cg.png` |
| 4 | 埃莉诺的初拥 | `love_night_supper` | 独立章节（夜间） | `er_event_love_supper_cg.png` |
| 5 | 公主抱约会 | `love_day_promenade` | 独立章节（闭店客人入场） | `er_event_love_promenade_cg.png` |
| 6 | 红心 Kiss | `love_trade_kiss` | 独立章节（营业交易） | `er_event_love_heart_kiss_cg.png` |
| 7 | 一起醒来 | `love_night_stay` | 独立章节（过夜/晨间） | `er_event_love_wakeup_cg.png` |
| 8 | 共浴 | `love_night_bathhouse` | 独立章节（夜间） | `er_event_love_bathhouse_cg.png` |
| 9 | 回家（结婚） | `love_a3_04` | 结局页 E1（`EndingPages`） | `er_ending_love_wedding.png` |

场景 1《看书害羞》从举书遮脸切至[《合书留人》](../Art/archive/love-book-2026-12-31/APPROVED.json)（`er_event_love_book_cg_2.png`），相册第 1、2 格分别记录。

恋爱线亲密多镜已接入全部 9 张正式 960 运行图：场景 4[《埃莉诺的初拥》](../Art/archive/love-supper-2026-12-20/APPROVED.json)纯线性三镜（`er_event_love_supper_cg.png` → `_cg_2.png` → `_cg_3.png`）；场景 7[《一起醒来》](../Art/archive/love-wakeup-2026-12-25/APPROVED.json)纯线性三镜（`er_event_love_wakeup_cg.png` → `_cg_2.png` → `_cg_3.png`）；场景 8[《共浴》](../Art/archive/love-bathhouse-2026-12-26/APPROVED.json)按作者分支测试方案接入互斥双支（首图 `er_event_love_bathhouse_cg.png` 已于 2026-12-26 画风对齐；选留索菲娅切 `_cg_2.png`，选索菲娅离场切 `_cg_3.png`），相册按已解锁画面有序回放。

### 2. 侍从线（E3《侍从柜台》 · 10 场 / 16 格）

| 序号 | 场景名 | 场景 ID | 接入方式 | 运行纹理（`Textures/Items/`，960×540） |
|---:|---|---|---|---|
| 1 | 用我自己的名字 | `v2_a0c2` | 内嵌主线（`MaidV2Story`） | `er_event_maid_signature_cg.png` |
| 2 | 改裙与围裙 | `v2_apron_prep` | 内嵌主线（`MaidV2Story`） | `er_event_maid_steps_cg.png` |
| 3 | 侍从店长 | `maid_trade_shopkeeper` | 独立章节（营业交易） | `er_event_maid_shopkeeper_cg.png` |
| 4 | 第一场演出 | `maid_stage_soundcheck` | 独立章节（闭店客人入场） | `er_event_maid_soundcheck_cg.png` |
| 5 | 主从 Play | `maid_night_steps` | 独立章节（夜间） | `er_event_maid_steps_cg_2.png` |
| 6 | 打扫高处 | `maid_trade_shutters` | 独立章节（营业交易） | `er_event_maid_shutters_cg.png` |
| 7 | 兔女郎 Play | `maid_night_costume` | 独立章节（夜间） | `er_event_maid_costume_cg_2.png` |
| 8 | 上层舞会 | `v2_a4c3` | 内嵌主线（`MaidGalaClosing`） | `er_event_maid_gala_cg.png` |
| 9 | 黄金体验 | `maid_night_encore` | 独立章节（夜间） | `er_event_maid_encore_cg.png` |
| 10 | 侍从柜台 | `v2_a4c4` | 结局页 E3（`EndingPages`） | `er_ending_maid_cg.png` |

场景 2《改裙与围裙》沿用原版坐姿女仆装图 `er_event_maid_steps_cg.png`（保留原键，老存档解锁不丢）；场景 5[《主从 Play》卷帘门三镜版](../Art/archive/maid-night-steps-2026-12-17/manifest.json)于 2026-12-17 接入三张正式资源，纯线性依次展示 `er_event_maid_steps_cg_2.png`（CG01）→ `er_event_maid_steps_cg_3.png`（CG02）→ `er_event_maid_steps_cg_4.png`（CG03）。

场景 7[《兔女郎 Play》红帘三镜校准版](../Art/archive/maid-night-costume-2026-12-17/manifest.json)于 2026-12-17 接入全部三张校准终图（无背带露背回眸 `er_event_maid_costume_cg_2.png` → V5 裸手俯视前倾 `er_event_maid_costume_cg_3.png` → 藏头俯视蹲撑 `er_event_maid_costume_cg.png`），纯线性演出并已清除全部旧版暗扣/横带/地毯/床台词冲突（100% 解锁全部三张，老存档兼容保留）。

场景 9《黄金体验》于 2026-12-17 接入三张正式资源。纯线性演出，首图为[回眸原图](../Textures/Items/er_event_maid_encore_cg.png)，贴近后切到[俯身近景](../Textures/Items/er_event_maid_encore_cg_2.png)，亲吻后、翻身仰躺前切到[斜俯视 V3](../Textures/Items/er_event_maid_encore_cg_3.png)。相册中对应第 13–15 格。

### 3. 后宫线（E4《两位老板娘》 · 10 场 / 16 格）

| 序号 | 场景名 | 场景 ID | 接入方式 | 运行纹理（`Textures/Items/`，960×540） |
|---:|---|---|---|---|
| 1 | 听色情故事 | `dual_trade_dice` | 独立章节（营业交易） | `er_event_harem_dice_cg.png` |
| 2 | 偷袭接吻 | `dv08` | 内嵌主线（`DualV2Story`） | `er_event_harem_first_kiss_cg.png` |
| 3 | 莉迪亚的约会 | `dv10` | 内嵌主线（`DualClosingDay`） | `er_event_harem_lydia_date_cg.png` |
| 4 | 点头 | `dv13` | 内嵌主线（`DualV2Story`） | `er_event_harem_nod_cg.png` |
| 5 | 莉迪亚邀请 | `dual_night_bath` | 独立章节（夜间） | `er_event_harem_bath_cg.png` |
| 6 | 争宠 | `dual_trade_brooch` | 独立章节（营业交易） | `er_event_harem_rivals_cg.png` |
| 7 | 恒温水疗池 | `dual_night_pool` | 独立章节（夜间） | `er_event_harem_pool_cg.png` |
| 8 | 双人接吻 | `dual_night_fireworks` | 独立章节（夜间） | `er_event_harem_fireworks_cg_2.png` |
| 9 | 双人床上邀请 | `dual_night_hotel` | 独立章节（夜间） | `er_event_harem_hotel_cg.png` |
| 10 | 两位老板娘 | `dual_final_shop` | 结局页 E4（`EndingPages` + `ChapterFinales`） | `er_ending_harem_shop_cg.png` |

场景 7[《恒温水疗池》](../Art/archive/dual-night-pool-2027-01-01/APPROVED.json)（`er_event_harem_pool_cg.png`）于 2027-01-02 接入为 `dv13 + 3` 晚（第 70 晚）独立泳衣双人夜邀，占后宫线相册第 9 格，至此四条路线达成 **`16 / 16 / 16 / 16 = 64` 格全满收官**。

后宫线亲密多镜已于 2026-12-24 接入正式 960 运行图（2026-12-25 补齐《双人接吻》第三镜）：场景 5[《莉迪亚邀请》](../Art/archive/harem-bath-2026-12-20/APPROVED.json)纯线性三镜（`er_event_harem_bath_cg.png` → `_cg_2.png` → `_cg_3.png`）；场景 8[《双人接吻》](../Art/archive/harem-fireworks-2026-12-23/APPROVED.json)纯线性三镜（新窗台双人近景 `er_event_harem_fireworks_cg_2.png` 排第 1 → 原烟花接吻特写 `er_event_harem_fireworks_cg.png` 排第 2，保留老存档解锁键 → 吻后空间站暗廊近景 `er_event_harem_fireworks_cg_3.png` 排第 3）；场景 9[《双人床上邀请》](../Art/archive/harem-hotel-2026-12-17/APPROVED.json)纯线性三镜（`er_event_harem_hotel_cg.png` → `_cg_2.png` 校准终图 → `_cg_3.png` 事后并肩余韵）。

> 注：旧后宫结局图 `er_ending_harem_cg.png` 已由 `er_ending_harem_shop_cg.png` 取代，并于 2026-12-03 从运行纹理目录清理。

### 4. 革命军线（E9《第二下》 · 9 场 / 16 格）

| 序号 | 场景名 | 场景 ID | 接入方式 | 运行纹理（`Textures/Items/`，960×540） |
|---:|---|---|---|---|
| 1 | 坐在窗沿 | `rev_trade_sill` | 独立章节（营业交易） | `er_event_revolution_sill_cg.png` |
| 2 | 旧伤 | `rev_trade_wrist` | 独立章节（营业交易） | `er_event_revolution_wrist_cg.png` |
| 3 | 皮衣摩托狂飙 | `rev_ride` | 独立章节（夜间） | `er_event_revolution_ride_cg.png` |
| 4 | 第一次杀人 | `v2_r3c1` | 内嵌主线（`RevolutionV2Story`） | `er_event_revolution_embrace_cg.png` |
| 5 | 出发前夜 | `rev_night_departure` | 独立章节（夜间） | `er_event_revolution_departure_cg.png` |
| 6 | 门外（重逢） | `v2_r4c4` | 内嵌主线（`RevolutionV2Story`） | `er_ending_revolution_cg.png` |
| 7 | 皮衣 Play | `rev_night_jacket` | 独立章节（夜间，柜台后行军垫） | `er_event_revolution_jacket_cg.png` |
| 8 | 按摩 Play | `rev_night_barracks` | 独立章节（夜间） | `er_event_revolution_barracks_cg.png` |
| 9 | 第二下 | `rev_final_second_knock` | 结局页 E9（`EndingPages` + `ChapterFinales`） | `er_ending_revolution_knock_cg.png` |

场景 3《皮衣摩托狂飙》从隧道疾驰切至[《隧道口刹停邀上后座》](../Art/archive/rev-ride-2027-01-01/APPROVED.json)（`er_event_revolution_ride_cg_2.png`），相册第 3、4 格分别记录。

革命军线亲密多镜已于 2026-12-24 接入正式 960 运行图：场景 5[《出发前夜》](../Art/archive/revolution-departure-2026-12-22/APPROVED.json)纯线性三镜（黑色战术服 V3 替换 `er_event_revolution_departure_cg.png` → 暗红床垫斜倚 `_cg_2.png` → 晨光背身披外套 `_cg_3.png`）；场景 7[《皮衣 Play》](../Art/archive/revolution-jacket-2026-12-22/APPROVED.json)纯线性三镜（原图 `er_event_revolution_jacket_cg.png` → 夹克滑肩侧卧 `_cg_2.png` → 脱外套拉链拉底 `_cg_3.png`）；场景 8[《按摩 Play》](../Art/archive/revolution-barracks-2026-12-20/APPROVED.json)统一为当铺橙色行军床垫纯线性三镜（橙垫俯卧回望 `er_event_revolution_barracks_cg.png` → 仰卧侧颜双腕交叠 `_cg_2.png` → 双臂撑垫俯身靠近 `_cg_3.png`）。

## 二、制作与校验规则

1. **排期真源**：`CG规划.xlsx` 与 `Content/CG章节/E*.md` 保持一致；可通过 `python tools/build_cg_chapters.py --check-sheet` 核对工作表。
2. **地点与尺度**：每张新增或重绘 CG 必须遵守 [CG_LOCATION_AND_PLACEMENT_PLAN.md](CG_LOCATION_AND_PLACEMENT_PLAN.md) 的售卖亭窗口边界与地点约束；尺度由作者逐格把控，Agent 不自行加码或减码。
3. **规格与导出**：统一采用 [CG_STYLE_CONTRACT.md](CG_STYLE_CONTRACT.md)（v5）像素画风，按供应商母图尺寸验收后以 `tools/export_cg_runtime_960.py` 单次 Lanczos 导出为 **960×540 无损 PNG**。
4. **耳饰连续性**：埃莉诺在前期常服/礼服与后期无耳饰阶段的耳饰须与当前立绘及剧情时间点一致（1.45/1.53 已全量校准）。
5. **后续扩展**：若后续从 [CG_CANDIDATES_BY_ROUTE.md](CG_CANDIDATES_BY_ROUTE.md) 增补新格位（如共同线或额外外出格），先更新 `CG规划.xlsx` 与本表后再生成与接入。
