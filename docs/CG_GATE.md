# 亲密 CG 日常调用

当前亲密 CG 强制依次执行五图仅换脸发、单独换装、原画幅换景、单独左右扩图至 16:9、单独校准画风。下文旧流程冲突处以本条为准。各阶段仅可用同一图 1 上一阶段通过稿，禁止联合派发、跳级或导出中间稿。退回已通过稿重做失败步骤，连续两次失败停止。超出预算必须先取得明确追加次数，常规重制指令不能代替追加授权。

制作人负责执行。每个镜头持续使用同一个目录，返修、换模型和换会话都回到该目录。脚本从项目根目录运行。

## 锁定

先打开五个原文件，按[五图分工](../Art/SCENE_CG_STYLE.md#亲密-cg-五图起稿)确认人物、服装阶段、场景和取景。将相对项目根目录的路径或绝对路径写入镜头目录的 shot.json。示例见[莉迪亚邀请 CG03](../Art/harem-000706_2/bath-cg03/shot.json)。新镜头最少填写 event、slot 和有序的 refs 数组。双人另填 "dual": true。图 2 和双人图 3 来自 PortraitsHD，图 5 固定为 Art/cg_style_master.png。

新镜默认 calls 为 0，limit 为 8，used 为空对象。移交时填已用总次数 calls、上限 limit 和各组已用次数 used。一次跨组请求只扣一次总量，各涉及组各记一次。开工余额锁定后不手改。历史尝试照实记账，禁止补造回执。沿用[止损规则](CG_STYLE_REFINEMENT_WORKFLOW.md#按原图分步替换与复核)，突破上限须作者另行授权。

~~~powershell
$d = 'Art/<镜头目录>'
python tools/cg_gate.py $d lock
~~~

只锁一次。cg-gate/lock.json 保存路径、角色、摘要和开工余额。人工仍要核对所选立绘是否属于正确角色。

## 预检与派发

图 1 必须先在 Art/qa/contours 登记原文件、摘要、定位锚点和分区折线，见 [2022 示例](../Art/qa/contours/2022.json)。至少两个严格区和两个锚点。手势、腕向和支点等决定姿态的可见轮廓优先列为严格区。预检和派发自动检测底图，起稿用图 1 自检。严格区偏移或无法测量时停下并回退至上一通过稿。缺区或工具失败必须停。默认使用居中横向扩图的坐标系，特殊裁切需先校准分区。

任务单禁止自由文本。程序从[预设表](../tools/cg_recipe.py)生成提示和图号。剧情不能改写姿态，旧稿手势不继承。服装和场地默认按参考图，也可按镜头指定已登记的 outfit 和 scene。新增预设应在代码中审核，不得夹带动作。五张任务单示例如下，每行单独存文件，底稿文件名必须对应真实回执。起稿五图中单人图 3–5 暂不启用，双人图 3 用于第二角色。起稿与换装保留原图画幅。每阶段先 finish 和 compare，再逐项目检登记。下阶段 preview 和 dispatch 均自动回查前序验收。最终 verify 仅接受画风阶段并递归核验整条链。

~~~json
{"tasks":{"draft":"transfer"}}
{"base":"01.png","tasks":{"outfit":"match"},"outfit":"departure"}
{"base":"02.png","tasks":{"scene":"replace"},"scene":"corner_mat"}
{"base":"03.png","tasks":{"expand":"sides"}}
{"base":"04.png","tasks":{"style":"master"}}
~~~

| 任务 | 自动附图 | 计数组 |
|---|---|---|
| draft | 原始五图 | draft |
| outfit | 底稿、图 1、图 3，双人另加图 2 和图 4 | character |
| scene | 底稿、图 1、图 4（corner_mat 改用《皮衣 Play》CG02） | render |
| expand | 底稿、图 1 | expand |
| style | 底稿、图 5 | render |

禁止联合修改。原图和上次通过稿仍须目视复核。被拦截或报错后保留原任务和底稿。重试不能减任务或插入额外文本。预检不调用模型、不扣次数。

~~~powershell
python tools/cg_gate.py $d preview next.json
~~~

检查 packet.images、args.prompt 和授权，查看每张附件。保留本次 token。内置生图由 Codex 使用 functions.exec 运行以下适配器。先读并确认项目脚本内容，变量 folder、spec、token 分别取镜头目录、任务文件名和预检返回值。不得手抄图片路径或修改 args。

~~~js
// @exec: {"yield_time_ms": 120000}
const source = await tools.exec_command({cmd:"Get-Content -Raw -Encoding utf8 tools/cg_imagegen.js"})
if (source.exit_code !== 0) throw Error(source.output)
const send = eval(source.output)
const {number, response} = await send(folder, spec, token)
store("cg-output-"+number, response.output_hint)
generatedImage(response)
~~~

仅当本镜内置起稿明确拦截且已记录，按备用流程读取技能并核对授权。在任务单增加 "provider":"Grok"，重新 preview 后执行以下命令。通过后会直接调用第三方一次，禁止额外手动发送。

~~~powershell
python tools/cg_gate.py $d dispatch next.json $token --provider Grok
~~~

## 回执与交付

派发前独占写入编号请求，输入或令牌变化即停。中断后先核实最后一次结果。以下编号换成实际编号，前三行按情况只执行一行。先将原始输出保存在镜头目录，文件名不得覆盖旧版本。后续编辑也保留原底稿。

~~~powershell
python tools/cg_gate.py $d finish 1 output 01.png
python tools/cg_gate.py $d finish 1 blocked '实际拦截信息'
python tools/cg_gate.py $d finish 1 error '实际错误信息'
python tools/cg_gate.py $d compare 1
~~~

compare 返回 failed、token 和 required_checks。failed 非空时不得交付。制作人打开原图、上次通过稿、候选稿和对应定稿，按 required_checks 逐项写下具体观察，含双手掌背方向、支点、脸型与眼睛、服装、背景透视和画风。有限区异常逐区核实。禁止占位、复制和自动签核。通过后将 token、decision（值为 pass）和 checks（以每个检查项为键、各自至少八字的不同观察为值）保存为 cg-gate/0001.review.json，编号随请求变动。

~~~powershell
python tools/cg_gate.py $d verify 5 05.png
~~~

verify 重新计算轮廓并核验目检记录。程序能检查记录完整性，不能判断记录内容是否属实。旧请求仅允许按原路径和摘要读取，不能重新派发旧文本。历史受管稿重导也需分区和目检记录。受管目录内的母图由 export_cg_runtime_960.py 导出时自动复核。既有未接管目录沿用原导出方式。历史记录可用 audit 复查附件，下例应报告缺 pose、identity、style。

~~~powershell
python tools/cg_gate.py Art/harem-000706_2/bath-cg03 audit 04.json identity outfit style
~~~

项目无法拦截平台直接调用，也无法向服务端追查每张附件是否被采用。记录证明本地构造的请求和登记的文件。禁止绕开入口后自行补写记录。测试使用 python tools/test_cg_gate.py，无需密钥。
