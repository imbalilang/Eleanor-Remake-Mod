# AI 文案生成管线 v8.2.3｜维护者交接与验收清单

**核查日期：2026-12-31　｜　适用对象：管线维护者、测试负责人、文案主控**

**建议继续小批量创作，暂不把自动通过作为最终采用条件。** 优先修复四件事：拒稿能从救稿入口重新获批、多图资料在抽稿后才校验、独立审稿可能看到完整写作梗概、成对单抽与预算计数冲突。先用离线回归解决这些问题，不必更换主笔或追加抽数。

## 一、接手后先做什么

|任务|建议负责人|当前问题|验收目标|
|---|---|---|---|
|P0-01|局修与裁决|救稿可能忽略拒票、截断和原始候选身份|不合格的原稿在复审前被拦截；已过机检不等于已采用|
|P0-02|请求编排|缺前场、缺图、附件超量发现太晚|可预见的输入错误不消耗抽位或模型调用|
|P0-03|独立审稿|单行梗概回流；异常结束与缺证据处理不严|审稿只接收获准资料，异常结果不可当作有效票|
|P0-04|双轨与预算|两个单抽占两轮，第四抽提前熔断|每轮两轨共用一次预占，总计最多三轮六抽|
|P1-01|剧情状态|错误事实可同时进入规划、审稿和回归用例|有来源和生效条件，覆盖不同交易结果及延期|
|P1-02|回归测试|错误轨名或低分轨截断仍可能通过金丝雀|先验证整批证据有效，再比较质量|
|P1-03|评分与编辑|短场对气泡切分敏感，局修未继承原评分策略|相同候选各入口同判，节奏不单独决定采用|
|P1-04|输入与路由|终态字数、场型与入口规则不一致|以实际内容校验，不靠改写地点或更换目录绕开规则|
|P2-01|实验评估|选后质量与生成、返工、采用数据未分开|按场景报告真实收益、误判与成本|

**读法。** L0 是发前检查，L1 是格式和语言统计，L2 是独立语义或图文审稿，L3 是人工冷读。本文的“已复现”指本地可重复的程序行为；“静态风险”指正文与执行条件可能冲突。勾选项是修复后的目标，不是当前已完成的工作。

**证据边界。** 以 17:42 的主入口 v8.2.3 为基线。交接前已复核六份脚本和状态表指纹。局修回执写 8.2.4，实战手册含 v8.3 小节，不能直接视为整套管线已升级。本文使用实际中文正文、正式解析器、冻结评分器和网络替身；未发起模型请求，未对真实图片作视觉判断，未做游戏实机复演。

## 二、已经修好的部分：保留为防退化用例

|检查项|本次复测|仍需注意|
|---|---|---|
|批量必真前情|旧版总览 0/61；当前四路线 55 场共 62 条，单章、总览和 L2 均保留 62/62。|字段完整不代表事实正确，见 P1-01。|
|批量分章|显式请求 A、B，正常两章通过；A、A、B、C 和只有 A 均被拒。|仅给蓝图未列目标 ID 时难以查全；允许警告不应使错误批次进入正式目录。|
|并发账本|A 预占、B 预占、B 完成、A 完成，两轮各两抽均保留。|保留逆序结算测试，另测重启、重复完成和换输出路径。|
|生成断流|明确失败抛错；无结束事件标记截断，主入口 L1 可拦截。|救稿、审稿还需继承并检查该状态。|
|NPC 别名|相同稿件和范本，传 `npc`、`npc_vanilla` 或范本路径均得到节奏下限 0。|局修默认仍为 0.50，不能假设自动继承。|
|局修结构|普通对白换说话人、区块 ID 变化已被拦截。|金额、切图相对位置仍有漏检。|
|金丝雀|非零退出、缺一抽、重复同轨均失败。|不同但不合法的轨名、次稿截断仍可误过。|

## 三、P0：四个优先修复任务

### P0-01　救稿必须继承原始失败原因

**复现：** 用《上层旧识》副本加一条短旁白和表情标记。原稿 L1 为 `PASS_LOW_CONF`，传入同一份完整 L2 拒票，仅改表情，不改正文。模拟复审固定返回六项全绿。

|入口|退出码|复审次数|结果|
|---|---:|---:|---|
|普通局修|2|0|`INELIGIBLE_MUST_REWRITE`，禁止采用|
|开启 `--allow-l1-rescue`|0|1|`FIX_APPROVED`，`ship_allowed=true`|

**原因：** 救稿入口按纯文本重算轻微错误，不核对是否确有 L1 拒绝，也未阻止已有 L2 拒票的候选进入。另测“断流＋一处机械瑕疵”，主入口已阻断，但失败诊断仍建议救稿。两者都说明原始执行状态没有完整传给修稿器。

**建议改法：** 生成、局修和终审共用逐抽记录。先验证原始状态和编辑范围，再决定是否值得调用复审。仅允许完整生成、确因可修机械项未过 L1、尚无有效拒票、改动命中原始问题的原稿走救稿；有 L2 局修票的走普通局修。原始状态缺失时先补证，不得依据纯文本推测。

```text
候选身份：scene_id + stage + round_id + draw_id + source_hash
审稿依据：facts_hash + policy_id + intro_hash + ordered_image_hashes + cut_map_hash
完成凭据：finish_reason + L1_failures + L2_report_id + final_text_hash + cold_read_receipt
```

- [ ] 原拒票、错配另一抽的票、断流、仅改表情、未修改命中行：均不得以救稿名义进入付费复审。
- [ ] 保留正对照：完整原稿仅一处允许的机械错误，修复后先过 L1，再过 L2，进入待冷读。默认救稿限两行、6% 汉字变动；如保留三行例外，单独检验 3% 上限。
- [ ] 对比每行所属区块、分支、图号和说话人。`800→80`、切图跨过一句对白均需结构复核，不能按“改动汉字很少”放过。
- [ ] `PASS_ALL`、`FIX_APPROVED` 只代表机器检查完成。只有后置切图及最终文本指纹与 L3 回执一致时，才允许采用；修订后旧回执失效，历史记录不覆盖。

### P0-02　多图校验必须早于主笔派发

**复现：** 使用本地替身验证，两张附件与完整前场确实按顺序进入 L2，默认请求温度为 0。但以下异常直到两抽完成后才暴露：

|输入|当前行为|目标行为|
|---|---|---|
|指定的前场文件不存在|抛出文件异常，账本仍为 `IN_FLIGHT`|预检拒绝，主笔与 QA 调用均为 0|
|指定的图片不存在|抽完才进入 `QA_INVALID`|预检明确指出缺失项，不启动本轮|
|三份各 5,000,000 字节的模拟附件|本地序列化的用户消息部分已达 20,001,316 字节|整包超限即停止，禁止依赖服务端拒绝|
|仅两张附件|固定的播放说明仍提到图 3|说明逐张对应实际数量和播放顺序|

- [ ] 按场型预检文件可读性、图片可解码性、数量、顺序、前场和锁定配文；保留母版，只对独立压缩副本计算上传字节与指纹。
- [ ] 在预占前按最坏情况估算整批，发送前再按真实编码、消息、附件和参数重算每个请求。工作目标 ≤16,000,000 字节，硬限制严格小于 20,000,000 字节。
- [ ] 超量先压缩；需要拆分时保留相邻图之间的过渡证据，未覆盖的切换不得判定已审完。
- [ ] 预占后的本地异常也必须结算。服务是否接收不明时记为 `UNKNOWN`，不自动重发；模型调用失败和正文质量失败分别记录。

### P0-03　阻止写作梗概进入独立审稿，校验审稿票有效性

**复现：** 给无标题单行 Brief 末尾加唯一标记。省略 `--qa-premise`，L2 收到整段梗概及标记；显式提供一句客观前提，标记消失。另测六项全绿但服务结束原因是 `failed`，仍可得到 `PASS`。单个红灯缺少证据时，当前会记入缺证据列表，但报告仍被视为有效。

- [ ] 优先使用独立客观前提或经验证的状态摘要；只将有明确标题标记且长度合规的行作为标题。普通首行不能替代前提。
- [ ] 对无标题单行、带标题多行、缺前提、显式前提四种输入做标记测试。允许前场已经发生的事实进入 L2，禁止创作任务、预期结论、机检分数进入盲审。
- [ ] 按接口约定校验成功结束状态，再核对六项完整性和唯一性。服务失败、异常终止、关键证据缺失只可进入待复核，不能记为合格或有效的拒稿样本。
- [ ] 事实硬伤必须包含原句、冲突依据和适用状态。甜度、玩笑或个别措辞偏好单列为软观察；没有人物或前情证据时，不得单独触发整篇否决。

### P0-04　两份单抽必须共享一个业务轮次

**复现：** 对话型多图剧场按手册分别发起稳态和冷切单抽，使用同一场次、同一账本，第二对更换 Brief。第 1、2、3 抽分别进入第 1、2、3 轮；第 4 抽在 `3/3 rounds, 3/6 draws` 时退出 4。两份候选都编号 D1，跨轨相似度为空。改输出父目录又会分出另一份默认账本。

**建议改法：** 在一次业务调用内支持两份系统提示和各自温度，按对预占，按抽结算。预算归属使用项目、路线、稳定场景和阶段；输出目录仅决定存放位置。内容指纹是去重依据，不应用于开启新预算。

- [ ] 连续三对在修改输入且预算充足时可各执行一次；第七抽在请求前被拒。每对有唯一轮次、D1/D2、两条实际预设和跨轨对照。
- [ ] 任一轨断流都要保留另一轨的完成稿；可供人工评阅，但该轮不得算作完整双轨实验。并发、重启、重放和改目录不得重置预算。
- [ ] 每次实际尝试独立记录通道、模型、降级、结束原因、用量和费用。候选数不等于请求数，未知成本不得记成零。

## 四、P1：恢复事实可信度，校准评分与回归

### P1-01　先校正住处资金来源，再补三组剧情路径

**优先修正：侍从线《安顿新住处》。** 状态表和金丝雀样本同时写成“靠分成搬家”。实际 P1 住处回执只在进度低于 20 时排入，分成则至少要进度 25、P3 已支付且结果已展示。正文是店主经王尔德出资一千信用点，埃莉诺追问如何偿还。谁付钱决定了这句追问是否成立。

建议把状态表与测试样本一起改为：“店主已通过王尔德垫付住处费用，埃莉诺带着回执来问怎么还。”同时统一“王尔德”姓名。将入场已知、本场应发生、分支可能发生和后文才知道的事实分开，避免规划与审稿共用同一条错误前提。

|场景|最小测试输入|验收断言|
|---|---|---|
|住处结算|进度 19，仅 P1 已付、P3 未付；再测两种母亲前情|分成收入为零。单章、批量、L2 和金丝雀均不得假设已有分成；不得默认母亲仍未获释。|
|台灯与围裙|只买其他日用品且高价、确实买灯、未成交；到访分别为次日和延迟一天|没有物品凭据就不说买了台灯或杯子；没有准确日差就用“上次”。现高价回执与“昨天”仍有静态风险。|
|革命军枪械|未成交与正常成交，分别读到首次提及“你挑的那把枪”|未成交不等于永远拿不到枪，但须有玩家可知的来源。若无铺垫，可回收此前教她的挑选方法。|
|革命军已修正例|暗号 `v2_r4c2 → v2_r4c3`；带药 `v2_r4c3 → v2_r4c4`|按场次顺序核验暗号改变撤离点、送药后绷带结藏在里侧；不因没有复述前情而误判。|

- [ ] 上述场景逐条记录进入条件、行为依据、结果与首次回指，不能只检查全篇是否出现关键词。
- [ ] 当前 55 场中仅 1 场显式提供说话人名单；12 场结局后日常仅《上层旧识》建档，24 个独立剧场 ID 尚未直接建档。优先给近期改写场景补阶段、地点、可见物、已知事实、可用说话人、时序和退场，不把整表交给主笔。

### P1-02　金丝雀先验执行完整性，再看稿件质量

现有检查已经拦截非零退出、缺抽和两轨同名。离线模拟表明，两条不同的虚构轨名仍能通过；一轨正常、另一轨低分且截断，若异常列表为空，也可能整批通过。只挑最高 P4 的稿件检查红线，会把“存在一份可用稿”误当成“实验完整”。

- [ ] 要求本轮 ID、场次、实际两轨身份、输入指纹和结束状态都一致。错误轨名、重复摘要、缺抽或断流使实验无效，不能更新基线。
- [ ] 两份完整但均未过质量门，应记为“实验有效、质量未达标”，不能与执行故障混成一类。
- [ ] 三场窗口金丝雀和八份锁定文件没有覆盖新增对话型剧场预设及室内范本。先补离线检查；初始建锁不得无条件覆盖已生效的锁。没有实测基线时明确标记，不能把缺省下限当作历史成绩。

### P1-03　节奏分与人工判断分开，修改前后共用评分策略

上次使用的气泡敏感性测试结果没有变化。保持角色、文字、标点和顺序不变，只在 NPC 台词一个逗号后增加气泡边界：12 场日常、91 个变体，12 次默认改写门判定翻转，涉及 4 场。下表为各场首个翻转点，不是平均收益。

|场景 ID|原 Axis2|拆分一次后的 Axis2|
|---|---:|---:|
|`love_daily_4`|0.138|0.665|
|`maid_daily_3`|0.144|0.514|
|`maid_daily_4`|0.372|0.755|
|`rev_daily_4`|0.143|0.533|

- [ ] 生成、独立复评和局修共用一个策略快照：路线、场型、任务类型、禁词、旧稿、评分器及阈值。特别验证 NPC 在主入口按 0 诊断、局修却恢复 0.50 的差异。
- [ ] 保留纯对白小于 30 字拒评、30–249 字低置信；拒评分数不得借用旁白或填零。少量 NPC 台词、交易说明、短场先试行“节奏提醒＋编辑复核”，与现行判定并行比较。
- [ ] 拆泡允许节奏分变化，但不应单凭它自动替换或重抽。将乱序、换人、错交易和删掉关键回指作为语义检查的负例。

### P1-04　按真实请求核验场型和输入

- [ ] 长度边界测试中，两轨都报 476 汉字，冷切加包装后实际为 545。明确 520 限制的是原材料还是最终非范本文本，分别记录原始材料、包装和真实总量。
- [ ] “用剧场形式展示”与“内容属于哪种戏”分开配置。当前白天商街对白可能因 `cg-theatre` 被一律判成夜戏冲突。补同一场景在室内、公共区域与真实交易节点的正反例。
- [ ] 旧适配器不再独立执行评分与派发，或明确仅允许离线准备。只有蓝图而没有场次 ID 时，先确定期望集合；重复、缺失、额外 ID 与截断不得因允许警告而流转。
- [ ] 入口、回执、手册使用同一个生效策略编号。单词“尽量避免”、重复风险和一票否决分别标明，不把写作建议当作程序门槛。

## 五、P2-01：用现有正文建立回归基准

与 1.71 中文基线逐键核对，24 场独立章节中 10 场有文字差异，4 场只改配文，以下 6 场改了图后正文。按正式解析器展开，切图指令不计入正文行数；使用实际路线、剧场模式和默认静态改写门，不另加禁词。

|场景|行数 / 切图数|纯对白汉字|P4_dlg|Axis2|L1 判定|
|---|---:|---:|---:|---:|---|
|看书害羞|24 / 1|223|0.699|0.900|PASS_LOW_CONF|
|兔女郎Play|27 / 2|239|0.538|0.935|PASS_LOW_CONF|
|黄金体验|28 / 2|282|0.605|0.895|PASS_GOLD|
|莉迪亚邀请|28 / 2|288|0.556|0.761|PASS_GOLD|
|双人床上邀请|30 / 2|253|0.506|0.887|PASS|
|出发前夜|28 / 2|247|0.464|0.784|PASS_LOW_CONF|

六份现稿全部通过 L1，其中 2 份金档、1 份普通、3 份低置信。**这是入选正文的现状，不是首抽成功率，也不是完整图文终审通过率。** 22 场含图后正文，展开为 23 条图后阅读路径，其中 20 条对白不足 250 汉字，含 2 条不足 30 字。

**保留两个正例。** 《看书害羞》通过放包、店主认出书的来路、放书再切图、主动留人形成完整的动作与关系推进。《出发前夜》先切图，再写“再睁眼时”，让读者知道已经跨夜。两种先后关系都成立，不应固化成一种切图顺序。除《看书害羞》外，另五篇大改稿均为 27–30 行、4 条旁白，建议匿名连读检验是否套模，不反向设配额。

- [ ] 每场同时保留原始尝试、过 L1、过 L2、人工否决、局修后保留与最终采用结果。没被审到的第二稿标为未审。
- [ ] 统计首轮可用率、第二轨独自救回数、两轨都失败的场次、每份最终采用稿的请求成本与返工量；第二轨独有收益只用两稿接受同级审查的场景作分母。
- [ ] 已知反例用于检查修复；未见场景用于检验泛化。同一场的衍生稿不跨组。手册中的 20 抽经验暂缺可逐抽核对的原始凭据，不作为本轮采用率依据。

## 六、建议验收顺序

1. **第一批：执行可靠性。** 先完成 P0-01 至 P0-04。保留正常样本，避免把误放修成全部拒绝。以复审前阻断、无漏账、无多余请求、两轨归属正确为验收依据。
2. **第二批：状态与复评。** 同时修正错误事实和回归样本，补交易、延期、切图与说话人约束。原有已通过用例必须继续通过。
3. **第三批：评价调整。** 冻结主笔与抽数，在同一组稿件上并行比较新旧策略。硬伤漏检不增加、干净稿误拒减少、实际返工不增加，再考虑采用。

## 附录 A：零请求复现与检查

从项目开发目录根运行，使用 PowerShell 7 和已有 Python 环境。不要开启联网探测、实测金丝雀或更新锁。

```powershell
python -B -X utf8 skills/game-dialogue-pipeline/scripts/probe_writer.py --offline
python -B -X utf8 skills/game-dialogue-pipeline/scripts/story_state_facts.py --file docs/story_state_facts.json --validate
```

下列脚本在内存中使用测试副本，网络连接被阻断，复审回包为固定替身，不写入文案。`OK` 表示满足该项期望，`GAP` 表示复现缺口。脚本用于诊断，不能只凭退出码判断。

```powershell
@'
import json, sys
from pathlib import Path
from unittest.mock import Mock, patch
sys.path.insert(0, "skills/game-dialogue-pipeline/scripts")
import apply_surgical_fix as fix, eval_macro_qa as qa, eval_p5 as ev
import story_state_facts as sf

labels = ["生造设定与世界观失焦", "物理时空与动作断层", "态度跳级与动机断裂",
          "说明书、常识违背与前后矛盾", "人设OOC与语态失真", "宏观打卡感与套路拼装AI味"]
def report(reject=False, reason="stop"):
    lines = []
    for i, label in enumerate(labels, 1):
        hit = "有。模拟拒稿证据" if reject and i == 5 else "无"
        lines.append(f"红灯{i}_{label}：{hit}")
    lines.append("质检结论：" + ("REJECT" if reject else "PASS"))
    return qa.parse_macro_qa_report("\n".join(lines), finish_reason=reason)

def check(name, ok):
    print(name, "OK" if ok else "GAP")

with patch("socket.socket.connect", side_effect=AssertionError("offline")):
    f = sf.load_state_facts(Path("docs/story_state_facts.json"))
    total = found = 0
    for route, route_data in f["routes"].items():
        overview = sf.format_for_architect(f, route=route)
        for scene in route_data["scenes"].values():
            for fact in scene.get("must_be_true", []):
                total += 1
                found += fact in overview
    print("facts", found, "/", total)
    check("overview", found == total and total > 0)
    text = "无标题单段梗概，稿末保留测试标记XYZ。"
    check("brief_isolation", "XYZ" not in (qa.extract_one_line_premise_from_brief(text) or ""))
    check("bad_finish", report(reason="failed")["verdict"] != "PASS")
    old = "[店主|对白|费用是800信用点。]"
    check("protected_amount", not fix.compute_surgical_diff(old, old.replace("800", "80"))["ok"])
    mark = "**切图**　img2"
    a = ["**CG后**", "埃莉诺　我去问过，她还得在那边待两天。", "店主　她让你转告我？", mark,
         "埃莉诺　你可不许先走，我去把东西拿来。"]
    b = [a[0], a[1], a[3], a[2], a[4]]
    check("cut_position", not fix.compute_surgical_diff("\n".join(a), "\n".join(b))["ok"])

    data = json.loads(Path("Content/post_ending_daily_v1.json").read_text(encoding="utf-8-sig"))
    scene = next(x for x in data["scenes"] if x["id"] == "love_daily_1")
    def fmt(x):
        who, txt = x["speaker"], x["text"]
        return f"[旁白|{txt}]" if who == "Narrator" else f"[{who}|对白|{txt}]"
    original = "\n".join(map(fmt, scene["lines"])) + "\n[旁白|没动。]\n[埃莉诺|表情|angry]"
    revised = original.replace("|表情|angry]", "|表情|smile]")
    rejected = report(reject=True)
    assert rejected["verdict"] == "REJECT" and report()["verdict"] == "PASS"
    for rescue in (False, True):
        spy = Mock(return_value=report())
        rc, result = fix.run_surgical_fix_pipeline(eng=ev.get_frozen_p4_engine(),
            original_text=original, edited_text=revised, mode="window", route="love",
            qa_report=rejected, allow_l1_rescue=rescue, max_cjk_change_ratio=0.06, qa_runner=spy)
        print("rescue", rescue, rc, result["final_verdict"], result["ship_allowed"], spy.call_count)
        check("honor_reject", not result["ship_allowed"] and spy.call_count == 0)
'@ | python -B -X utf8 -
```

当前基线输出：

```text
facts 62 / 62
overview OK
brief_isolation GAP
bad_finish GAP
protected_amount GAP
cut_position GAP
rescue False 2 INELIGIBLE_MUST_REWRITE False 0
honor_reject OK
rescue True 0 FIX_APPROVED True 1
honor_reject GAP
```

修复后应保留正常对照组的有效性，并消除上述 `GAP`。如果实现改为要求额外凭据，测试也须构造相应的合法对照组；不能把因缺少测试数据而一律报错算作修复。

## 附录 B：维护定位与复测快照

路径相对开发目录根。下表仅供定位；问题、复现和验收条件已在正文列全。

|任务|文件|行号|定位|
|---|---|---|---|
|P0-01|`skills/game-dialogue-pipeline/scripts/apply_surgical_fix.py`|70–85,143–191,342–398,552–625,686–691,1028–1069|资格、结构、复审、采用信号|
|P0-01|`skills/game-dialogue-pipeline/scripts/run_writer.py`|736–753,1209–1219,1429–1453|失败诊断、截断状态与轮次裁决|
|P0-02|`skills/game-dialogue-pipeline/scripts/run_writer.py`|435–451,1105–1142,1312–1360|请求尺寸、预占与附件读取顺序|
|P0-02|`skills/game-dialogue-pipeline/scripts/eval_macro_qa.py`|96–129,319–397|图序、附件编码、审稿调用与回执|
|P0-03|`skills/game-dialogue-pipeline/scripts/eval_macro_qa.py`|69–77,132–220,294–300|前提提取、报告有效性和合并判定|
|P0-03|`skills/game-dialogue-pipeline/scripts/run_writer.py`|1326–1333|未传独立前提时的回退|
|P0-04|`skills/game-dialogue-pipeline/scripts/run_writer.py`|229–317,345–366,454–563|单抽编号、账本归属、轮次与抽数|
|P0-04|`skills/game-dialogue-pipeline/scripts/_llm_client.py`|248–299,336–426|结束事件和真实重试次数|
|P1-01|`docs/story_state_facts.json`|143–176,218–261,470–486,520–536,576–637,836–862|前情和回收|
|P1-01|`skills/game-dialogue-pipeline/examples/canary_set/canary_maid_window.md`|1–4|住处资金来源的测试前提|
|P1-01|`Content/maid_v2.json`|1364–1375,1513–1518,1575,2265,2392–2417|台灯回执和垫款对白|
|P1-01|`src/MaidV2Story.cs`|72–91,203–207,298–318|排期与品类条件|
|P1-01|`src/MaidDividends.cs`|23–29|分成触发条件|
|P1-01|`Content/revolution_v2.json`|717–744,1281,1859,2049,2099–2114,2296|未成交与武器、暗号与绷带|
|P1-01|`src/RevolutionV2Story.cs`|107–113,158–176,256–258|交易结果和剧情推进|
|P1-02|`skills/game-dialogue-pipeline/scripts/run_canary.py`|40–55,124–191,238–252|锁范围、实验有效性和基线|
|P1-03|`skills/game-dialogue-pipeline/scripts/eval_p5.py`|265–359,390–425,552–724|节奏、短场与判定|
|P1-03|`skills/game-dialogue-pipeline/scripts/run_writer.py`|954–968|主入口 NPC 策略|
|P1-03|`skills/game-dialogue-pipeline/scripts/apply_surgical_fix.py`|985–990,1108–1128|局修的独立默认值|
|P1-04|`skills/game-dialogue-pipeline/scripts/eval_prompt_gate.py`|510–583,694–702|载荷及场型冲突|
|P1-04|`skills/game-dialogue-pipeline/scripts/run_architect.py`|260–283,475–529|批次 ID 与拆分输出|
|P1-04|`tools/cg_writer/run_decoupled.py`|116–173,195–201|旧入口策略|
|P2-01|`Content/CG章节/E1_回家.md`|49–103|放包、放书、留人|
|P2-01|`Content/CG章节/E9_第二下.md`|207–219|跨夜切图|
|P2-01|`tools/build_cg_chapters.py`|43–134|图后分段与可达选择解析|
|P2-01|`skills/game-dialogue-pipeline/references/writing-and-brief-guide.md`|61–80|多图和局修规范|

便于核对同一复测环境，以下为审阅时 SHA-256 的前 16 位。若指纹已变，先重跑对应测试再引用本文结论。

```text
skills/game-dialogue-pipeline/scripts/run_writer.py  eef6e8d844b73613
skills/game-dialogue-pipeline/scripts/eval_macro_qa.py  1b01cd0c1106f78f
skills/game-dialogue-pipeline/scripts/apply_surgical_fix.py  b912f64790f2a103
skills/game-dialogue-pipeline/scripts/eval_p5.py  efc2526dda96ae6c
skills/game-dialogue-pipeline/scripts/run_canary.py  faedc27a1f919fa6
skills/game-dialogue-pipeline/scripts/story_state_facts.py  a9c42f4b12cc77be
docs/story_state_facts.json  77755e5ba6782e23
```
