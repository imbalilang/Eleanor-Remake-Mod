# R18Hub 本地构图检索

正式选图按[图 1 选取规范](CG_REFERENCE_SELECTION.md)使用 `cg_gate.py` 的 `ref-scout` 与 `ref-check`。`ref-search` 用于快速摸底，不生成选图凭证。旧版 [cg_hub.py](../tools/cg_hub.py) 仅作补充。无需启动 R18Hub 服务。

## 新评分库与任务反馈

优先通过项目入口查 R18Hub。先在镜头目录准备 shot.json，至少含真实 event、slot，可加 constraints 对象和 profile（默认 game_intimate_cg，日常用 game_daily_cg）。示例命令在项目根目录执行。

```powershell
python -B tools/cg_gate.py $shot ref-search --tags bath,onsen,bathing --layout solo_1girl --angle from_above --landscape --limit 10
python -B tools/cg_gate.py $shot ref-info 388664
```

ref-search 按标签与结构两组交替返回，ref-scout 增加交集通道，按 file_id 去重，每部作品至多两张。限 B 级以上、二次元、整图用途。检索优先使用本机回环接口，无法使用时读取本地 CLI。关键词是 WD 标签，结构可传 --pose lying_back 等。候选不足时可去掉横幅过滤另查。ref-info 的编号仅示例，388664 已由《黄金体验》首镜采用，在其他槽位会被排除。

入选前仍需按下文检查原图。将来源写入 shot.json 的 hub_refs.a，独立图 1B 用 hub_refs.b，共用图只写 a。每条包含 file_id、work_uid、sha256、reason、crop（原图像素左上右下，右下不含）、可选 mirror。先裁后镜像，保存无缩放的无损 PNG。锁定时查实库匹配原图与预裁像素，身份、历史限制、镜像许可或哈希不符均不派发。保留完整审核和来源记录在本机，切勿将私人路径提交入库。

```powershell
python -B tools/cg_gate.py $shot ref-feedback a accepted
python -B tools/cg_gate.py $shot ref-feedback b shot_rejected --reason "该支点与目标场景冲突"
```

按实际结果选一个命令。正式采用只读取已记录的 approved 或 installed。未选和镜头否决分别用 not_selected 与 shot_rejected，需已经停轮或做出决定，并注明理由。默认只预览。确认事件后用同一命令追加 --apply 和预览返回的 token，桥接脚本按身份去重。两路共用参考图时统计两路总请求和有效输出，不把两张首稿压成一个布尔值。检索、预览和归档不会自动改写 R18Hub。

## 旧缓存与补充查找

```powershell
python tools/cg_hub.py refresh
python tools/cg_hub.py find 共浴 --min-width 1280 --aspect 1.25 --limit 6
python tools/cg_hub.py find 兔女郎 --kind gallery
python tools/cg_hub.py find 按摩 --work 32388 --variants --limit 5
python tools/cg_hub.py find --file 1626112
```

使用旧缓存检索前，首次使用、目录搬迁或 R18Hub 重新整理后执行 refresh。读取 J 盘 R18Hub 的 config/config.json 所指向的 db_path，当前为 I 盘 R18HubData/catalog.db。另装位置可在子命令前指定 --config。数据库按只读模式打开。缓存位于本机 %LOCALAPPDATA%/EleanorCG/references.sqlite，含私人路径和检索文本，勿提交或打包。刷新时整库重建元数据缓存，无需复制原图。

- 关键词支持兔女郎、女仆、共浴、接吻、床、按摩、礼服的多语言扩展。空格分组要求同时命中，带引号的 "温泉|風呂" 表示任选。可输入画师名或文件名。matched_in 标明第一个匹配位置，作品标签、目录名均不能证明单张画面的内容。
- 默认每次最多查 80 条记录，每个目录只返回一张，按作品轮换。需要更多时用 --offset 接上 next_offset，或用 --budget 扩大范围。指定 --variants 展开同目录。此处只做来源分散，同目录可能有不同构图，不同目录也会有重复。
- --aspect 表示最低宽高比。能向两侧扩图的方图可省略此参数。--min-width 限制原图像素宽度。候选从实时库复核路径、状态、大小，现场读图头。--file 单查会完整解码、计算 SHA-256。返回空时先刷新并重新核对来源，勿用同名图替换。
- 范围为 image 类别的 gallery、cg、illustration 中未受保护的活动静图。按元数据排除部分漫画、真人和不合适的年龄线索。整部作品的标签可能误排，缺少标签也可能漏排。文件夹与单图的画风、人数、年龄、姿势均需看原图确认。

## 送入一体化起稿前

先按[图 1 入选条件](SCENE_CG_STYLE.md#图-1-的主动选取)打开原图审核。仅保留明确成年、非真人、机位和支点适合当前镜头的插画。排除年龄不明、漫画分格、文字遮挡、姿态不成立和已否决构图。按实际画面记录人数、机位、身体朝向、承重位置、手心朝向、遮挡与横裁余量。只借局部时标为 C，不作为整图轮廓基准。

旧缓存命中的库内图片仍须在 ref-scout 中找到对应编号，并用 ref-info 核实原件，按上文绑定 hub_refs。原图先定 16:9 裁框，预裁图用于起稿与复核。其余参考按[派发入口](../docs/CG_GATE.md)选取。检索工具不会上传图片、调用生图或自动判定入选。
