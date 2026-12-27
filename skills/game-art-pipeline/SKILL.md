---
name: game-art-pipeline
description: >-
  游戏美术资产盘点、角色立绘与表情差分、事件 CG 选图、并发起稿、局部校准及独立验收。
  支持 Eleanor 项目双构图、逐人预检、匿名选稿、跨镜头连续性、限额与离线回归。
metadata:
  version: 2.9.2
---

# 游戏美术制作与验收 v2.9.2

先确认任务属于资产检查、制作、归档还是实装。检查与盲测仅在本机完成。只做美术时保留正文。禁止代签、自动重抽、改附件或将候选写进正式目录。发布另需明确授权。

## 执行入口

识别 Eleanor Story Expand 后先读 [项目速查](references/eleanor.md)、[资产包](packs/eleanor_story_expand.json)、仓库 AGENTS.md、docs/CG_GATE.md。**仅由项目 tools/cg_gate.py 派发**。核实仓库版本、模型路由和资产包与任务相符。技能目录的 scripts 仅供测量和回归。其他项目先确定其资产来源与授权，禁止套用本包人物、目录和场景。立绘和表情工作以项目定稿角色、透明边缘、画幅和实装尺寸为准。

## 镜头生产

1. 按玩家实际看到的分支顺序读同章前后镜、作者保留与否决记录。记录服装结构及配饰、支撑物、空间、光向、表演及允许变化。先确定镜头，再配整章文案。
2. 新增用 new，重制用 redesign，保留镜头定向修改用 calibration。前两者优先选高质量商业二次元插图，核对原始来源和透视。对照作者图库、棕色尘埃2、R18Hub、画集，按动作、承重、视线、构图查找，排除题字、遮挡或主体数量不合的图。纯姿态模型仅作补充。作者已指定图 1 则以其为准。重制使用现役图作对照，禁止用作图 1。局部校准以现役图作底图，明确目标和可改区域。
3. 逐人检查图 1、定稿立绘或统一表情、全身服装和环境真源。确认成年身份，提示省略具体岁数与外表年龄。表情锚定骨相，表演由剧情决定。各路线预裁 16:9，独立锁定姿态。单人近景脸高目标 14%，下限 13%，双人及全身每人 9.5%。wide 仍需人脸，pov_headless 仍需人体。实测失败先检查定位和取景。刻意倾斜记录理由。
4. 按 [选稿及终审](prompts/stage_templates.md) 经 lock、preview、dispatch。普通双路 OpenAI 与 Grok 1K，特殊组合提前选 Seedream 5.5 与 Grok 1K，按 openrouter-image-gen 运行。每路 3–4 张聚焦参考，80–130 词英文正向提示，一次完成场景。可用不同图 1，身份服装真源一致。局部校准单次内置编辑。请求失败记录费用风险，单独统计有效出图，禁止静默重试。
5. 先看匿名对照，再分开检查人物与技术证据。仅胜稿按需做一次 Grok 画风校准和一次 OpenAI 安全方块局修，合并前检查放大图。始终对照该路线原始姿态。每条候选路线最多 3 次请求，含起稿。每个任务最多两轮，共 6 次请求。双败、仅持平的重制或两处结构硬伤停止该轮。换图从头预检，不换任务号规避预算。
6. [复核](references/review.md) 要求独立审阅、五项技术与审美门禁、单独身份及表演否决、连续性证据及五项完整像素测量。像素 4/5 双审逐项解释，3/5 及以下追加母图与同级对照。作者预览用 author-preview。遇校准退步可用 reassess 复评已选原稿，保留初选和停轮记录。正式交付须通过 verify。作者决定、归档、实装分别记录。统计首稿、成组可用率、调用与作者否决率，分清历史回放与真实生产。

## 离线验证

从技能目录运行以下命令。两套技能共用项目内 Art/pipeline-calibration-v1/frozen-292 的只读图像。安装时连同仓库资源保留。运行标识不可复用。

```powershell
python -B scripts/benchmark.py --check
python -B scripts/build_calibration_bench.py --tag dev_run01
python -B scripts/build_holdout_bench.py --tag holdout_run01
python -B scripts/benchmark.py --tag jacket_run01
```

只向评审交付各轮 blind 子目录和必要角色/任务资料。填完 review.json 后由协调者执行 python -B scripts/benchmark.py --score <本轮目录>。保存独立结果，禁止把标签、历史分数或 private-key.json 发给评审。修改评审口径时分别比较合格放行和问题拦截，禁止按留出集逐例调词。历史题已用于研究时须另备未见样本再报告泛化率。只重建图板不视为完成盲审。
