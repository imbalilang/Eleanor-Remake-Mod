# 《兔女郎 Play》/ 多 CG 亲密章主笔与复评

> **推荐新入口（2026-12-17 定案 · `v5.4.1` / `v6.3` 极简一句话方向版）**：多 CG 亲密章请优先使用解耦双轨入口 [run_decoupled.py](run_decoupled.py)，**严禁把窗口戏（`v5.4.1`）与全屏剧场（`v6.3`）塞进同一请求**，也不要把 `**切图**` 语法、多余选项或道具清单塞给主笔：
> - **连续递进型多图**（如 `chapters/maid_night_encore_decoupled.json`，Mode D）：主笔只看 1 句自然走位流一气呵成写纯线性 `**CG后**`，定稿后用技能包里的 `scripts/insert_cg_cuts.py` 纯插 `**切图**`；
> - **高摩擦跳镜/展示型多图**（如 `chapters/maid_night_costume_decoupled.json`，Mode C）：主笔只看图 1 自由写高分母稿，后置将背面展示图与终局图**全部挂在纯线性共用段**（严禁加假差分选项或把 CG 放进分支选项导致玩家漏图鉴）。
>
> ```powershell
> # 离线预览解耦后的系统/用户提示（0 费用）
> python -B -X utf8 tools/cg_writer/run_decoupled.py --chapter maid_night_encore_decoupled --stage theatre --out dist/preview-encore
> # 实跑双抽 + 冻结 P5 评分
> python -B -X utf8 tools/cg_writer/run_decoupled.py --chapter maid_night_encore_decoupled --stage theatre --out dist/run-encore --send
> ```

以下为原整章历史对照入口（保留用于旧归档复评，不用于新章铺量）：
这是项目内的 `game-dialogue-pipeline` 入口，当前配置对应侍从线第 58 晚。每个候选从睡前引子到最后一张画连续写完。两份候选使用相同的系统提示、用户提示与生成参数，单独建立请求，各写一整章。生成、评分均不修改正式资源。

[双稿试读与评审](../../Art/maid-costume-u2-2026-12-15/README.md) · [章节配置](chapters/maid_night_costume.json) · [组装模板](prompts/chapter.md)

## 本轮修复范围

- [出场人物](context/maid_cast.md) 与 [第四幕当晚状态](context/maid_act4_after.md) 只提供写作背景。人物资料取自旧档同章 v5.4 批次，第四幕更新为旧约已结清。旧 U2 请求所用的外部世界书和客户端不齐，无法逐字恢复。
- 将旧档 [v5.4 窗口指导](prompts/window_v54.md) 和 [v6.1 剧场指导](prompts/theatre_v61.md) 分别用于同一请求的前后半场。只加载一次技能自带的人类范例。锁定睡前提示和图上首句，其余正式正文和评价数据不送给主笔。
- 三幅画只传场景说明。程序记录源图 SHA-256，按 A6、B15、C1 检查画面顺序。实际稿的输入快照存放在 [inputs](../../Art/maid-costume-u2-2026-12-15/inputs/)。读稿后才补入的兔耳连续性说明和画外留白提示适用于后续请求。
- 两次独立请求使用技能的 OpenRouter 客户端与 Responses 参数，模型为 `google/gemini-4-argon`，输出上限 8000 tokens。为取消技能通用调用函数的重试循环，直接读取响应流，同时关闭 SDK 自动重试。保留原始增量、实际返回模型、耗时和服务端返回的用量与费用，不记录密钥。
- 不修改系统安装的技能、旧写作工具、冻结权重或 P5 算法。本入口处理当前侍从线场景的两选项与合流，默认使用三张参考图。对照模式可缩减到两张或一张，尚未迁移其余章节。

## 在项目根目录运行

使用 Python 3.11 与本机已安装的技能依赖。默认技能路径为 `~/.agents/skills/game-dialogue-pipeline`，也可以用环境变量 `GAME_DIALOGUE_SKILL` 指定。离线验证不需要密钥。

```powershell
python -B -X utf8 tools/cg_writer/test_pipeline.py -v
python -B -X utf8 tools/cg_writer/score.py --verify-archive Art/maid-costume-u2-2026-12-15
```

下面的命令只生成两段提示和请求清单，便于核对。本轮以后的新请求会使用目前工作区的模板。

```powershell
python -B -X utf8 tools/cg_writer/run.py --out dist/cg-preview-01
```

仅在明确需要下一轮付费双稿时使用 `--send`。技能从进程环境读取 `OPENROUTER_API_KEY`。每轮使用新目录，已存在的目录会直接报错。断流时保留已收到的文字，检查各自的 `call.json`，不自动补抽。

```powershell
python -B -X utf8 tools/cg_writer/run.py --out dist/cg-pair-01 --send
python -B -X utf8 tools/cg_writer/score.py dist/cg-pair-01
```

## 单图和双图对照

[试读四稿及对照结果](../../Art/maid-costume-anchors-2026-12-15/README.md)。从已保存的三图输入生成两组测试提示，保留开场 A6。两组间仅差 B15 说明及对应的切图要求。单图模式不要求切图，双图模式合流时切一次。参考目录使用保存的提示词和章节配置，避免后续模板修改影响对照。

以下命令只预览输入或验证现有结果，均不发起付费请求。对照组归档直接引用原美术文件，校验时需要项目内的参考图。

```powershell
$ref = 'Art/maid-costume-u2-2026-12-15/inputs'
foreach ($n in 2,1) {
    python -B -X utf8 tools/cg_writer/run.py --reference $ref --anchors $n --out "dist/cg-preview-count-$n"
    python -B -X utf8 tools/cg_writer/score.py --verify-archive "Art/maid-costume-anchors-2026-12-15/$n"
}
```

## 第 58 晚人物卡对照

[两份试读和评分](../../Art/maid-costume-cast-2026-12-15/README.md) 使用上轮双图组的实际输入。`--current-cast` 只替换第四幕之前的[人物卡](context/maid_cast_act4.md)，保留第四幕、对白范本、场景、画面说明及整份系统提示。此选项与 `--anchors` 分开使用，默认三图生成流程不受影响。

```powershell
python -B -X utf8 tools/cg_writer/run.py --reference Art/maid-costume-anchors-2026-12-15/2/inputs --current-cast --out dist/cg-preview-cast
python -B -X utf8 tools/cg_writer/score.py --verify-archive Art/maid-costume-cast-2026-12-15
```

## 怎么读报告

`raw.txt` 是直接收到的正文。`clean.txt` 是技能词表微调版。`script.md` 按游戏解析器要求补空行，超过 32 字的发言和旁白在可用标点处换行，记录在 `game_only_wraps`。计分始终使用换行前的文本，保留超长提示。`scores.json` 中 A、B 是原稿，后缀 `_clean` 标记词表版。新一轮评分时基线取当时工作区的正式章节，归档复评读取当次保存的 `inputs/old.md`。

- `window` 和 `theatre` 分别评窗口及含两个选项的图后剧场，都不计已锁定的引子和图上配文。按游戏原生解析规则校验，正式稿保留原有切图数量。
- `pathA`、`pathB` 分别是选项一、选项二的实走文本，独立于稿名 A、B。含窗口、一次图上配文、选中的店主台词与对应反应、合流，排除睡前引子。沿用前次复核的剧场模式，不对全路径套用单段 48 行限制。窗口用语可能被全路径的剧场词表命中，须回看原文。
- P4 指冻结模型的纯对白分。与正式稿同一位置比较，下降达到 0.100 即标记 `p4_veto`。样本少于 250 个对白汉字的记录另标低置信度。检查 `pareto` 的窗口、图后判定，以及 P5 至少 0.600 和文本硬性检查。任何通过都不等同于自动替换。
- `review` 另列长度偏差与需要复读的词句。两条分支分别对照下一张图，检查服装与走位，再核对人物关系、当铺空间、说话人和图三留白。关键词仅提醒，不能据此自动改文。
