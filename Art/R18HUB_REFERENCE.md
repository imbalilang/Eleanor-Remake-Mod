# R18Hub 本地构图检索

在项目根目录使用 Python 3.11 和 Pillow 运行 [cg_hub.py](../tools/cg_hub.py)。这是一体化起稿的图 1 补充来源。无需启动 R18Hub 服务。

## 查找原文件

```powershell
python tools/cg_hub.py refresh
python tools/cg_hub.py find 共浴 --min-width 1280 --aspect 1.25 --limit 6
python tools/cg_hub.py find 兔女郎 --kind gallery
python tools/cg_hub.py find 按摩 --work 32388 --variants --limit 5
python tools/cg_hub.py find --file 1626112
```

首次使用、目录搬迁或 R18Hub 重新整理后执行 refresh。读取 J 盘 R18Hub 的 config/config.json 所指向的 db_path，当前为 I 盘 R18HubData/catalog.db。另装位置可在子命令前指定 --config。数据库按只读模式打开。缓存位于本机 %LOCALAPPDATA%/EleanorCG/references.sqlite，含私人路径和检索文本，勿提交或打包。刷新时整库重建元数据缓存，无需复制原图。

- 关键词支持兔女郎、女仆、共浴、接吻、床、按摩、礼服的多语言扩展。空格分组要求同时命中，带引号的 "温泉|風呂" 表示任选。可输入画师名或文件名。matched_in 标明第一个匹配位置，作品标签、目录名均不能证明单张画面的内容。
- 默认每次最多查 80 条记录，每个目录只返回一张，按作品轮换。需要更多时用 --offset 接上 next_offset，或用 --budget 扩大范围。指定 --variants 展开同目录。此处只做来源分散，同目录可能有不同构图，不同目录也会有重复。
- --aspect 表示最低宽高比。能向两侧扩图的方图可省略此参数。--min-width 限制原图像素宽度。候选从实时库复核路径、状态、大小，现场读图头。--file 单查会完整解码、计算 SHA-256。返回空时先刷新并重新核对来源，勿用同名图替换。
- 范围为 image 类别的 gallery、cg、illustration 中未受保护的活动静图。按元数据排除部分漫画、真人和不合适的年龄线索。整部作品的标签可能误排，缺少标签也可能漏排。文件夹与单图的画风、人数、年龄、姿势均需看原图确认。

## 送入一体化起稿前

先按[图 1 入选条件](SCENE_CG_STYLE.md#图-1-的主动选取)打开原图审核。仅保留明确成年、非真人、机位和支点适合当前镜头的插画。排除年龄不明、漫画分格、文字遮挡、姿态不成立和已否决构图。按实际画面记录人数、机位、身体朝向、承重位置、手心朝向、遮挡与横裁余量。只借局部时标为 C，不作为整图轮廓基准。

确定图 1 后将 --file 返回的 path、sha256 放入逐镜记录的 composition_reference，同时保留 work_uid、file_id 和选用理由。原图先定 16:9 裁框，预裁图用于起稿与复核。其余参考按[派发入口](../docs/CG_GATE.md)选取。检索工具不会上传图片、调用生图或自动判定入选。
