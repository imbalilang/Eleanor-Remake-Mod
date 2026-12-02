# 1.55 发布记录（2026-12-02）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

- 侍从线王尔德流程补全：新增《王尔德的门路》项目介绍来访；购买 P1「安顿」（1000 信用点）后触发《新屋安顿》专用回访，修复付款后长时间无人来访、只能等待的问题。
- 新增《改裙与围裙》等侍从线过渡来访；第四幕晚会改为闭店时普通客人入场，完成后直接进入睡眠并继续原有关门流程。
- 24 个独立 CG 章节新增英/日/韩文本（359 个 `er_cgchap_*` 键），并补入 CG 后继续对白与选择；后宫结局后日常轮换扩展。
- 简中/英/日/韩键数增至 3,692，键集一致。
- 不改原有路线、目标日或结局判定；保留 1.54 闭店 CG 入店、1.53 表情校准、1.52 韩语校对及更早内容。
- 路线图仍为 1.51（本次未请求路线图维护）；Nexus 未发布。

## 验证

- `python tools/build_content.py`：zh/en 各 3,692 键。
- `python tools/build_cg_chapters.py --check-sheet`：36/36，24 个独立 CG 章节 359 键双语检查通过。
- `python tools/check_project.py`：通过（含 CG 章节英文与 manifest 字体检查）。
- ja/ko 与 zh 均为 3,692 键，0 missing / 0 extra。
- Release 编译：0 警告、0 错误。
- Workshop 包：280 文件，66,232,270 bytes；ZIP SHA-256 `070ADB9F5E054DDB8CB43C4909D89D7C0D2DE5A9159BB99C832AFDF36205338F`。

## 发布状态

- 2026-12-02T10:08:03Z 以 content-only 模式更新原条目，`-KeepDescription`，未传 `-NotesFile`；Steam 返回 `k_EResultOK`，耗时 7.05 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 66,232,270 bytes；`time_updated` 1796206082；条目公开（`visibility=0`）、未封禁（`banned=0`）。
- 本地 Steam Workshop 缓存仍显示 1.54，属缓存延迟；Web API 文件大小与 1.55 包一致。
- 证据：`dist/workshop-1.55/`（`release-files.json`、`publish-result.json`）、`dist/EleanorRomance-1.55.zip`。
- GitHub `main` 随本次 1.55 提交同步。
