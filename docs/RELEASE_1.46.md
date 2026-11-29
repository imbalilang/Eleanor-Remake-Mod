# 1.46 发布记录（2026-11-29）

原创意工坊条目：[3834588749](https://steamcommunity.com/sharedfiles/filedetails/?id=3834588749)。

## 范围

本次基于 1.45 新增高清立绘画质并修正表情差分，升版本号至 1.46：

- 新增 `src/PortraitQuality.cs` 与 MOD 配置「立绘 / Portraits」画质选项：`Auto`（默认）、`Standard`（常规）、`HD`（高清）。`Auto` 仅在启用《少女当铺》高清包（Steam 工坊 3842430578，`cute_portraits_hd`）时使用高清，否则使用常规；切换选项会立即刷新当前店内立绘。
- 新增 `PortraitsHD/`：115 张 1470×1070 透明纹理（21 张基础立绘 + 94 张表情差分）及 `index.csv` 站位数据，显示位置与常规版一致；按需加载，缓存上限 16 张，未启用高清包时不加载；缺失或解码失败自动回退常规版。
- `Patches.GetSprite`、`PortraitCompat.GetLocalSprite` / 别名解析、`StoryPresentation` 的存档立绘恢复全部接入画质选择：HD 精灵会被识别为本 MOD 资源，恢复存档时写回常规精灵，避免别名或外部 MOD 图标被误升级。
- 修正 35 张表情差分（埃莉诺常服/无耳饰/拾荒/礼服/女仆/革命军，莉迪亚日常/约会，索菲娅）的耳饰、腮红、眼神与服装边缘。
- `EleanorRomance.csproj` 新增 `UnityEngine.ImageConversionModule` 编译引用；`build.sh`、`tools/package_release.ps1`、`tools/package_nexus.ps1` 打包 `PortraitsHD/`。
- 本地化新增 2 个画质配置键，简中 / 英文 / 日文 / 韩文均为 3,160 键并保持键集一致；补入 `tools/ja_translations.json`（3,160/3,160）与 `tools/ui_text_zh.json` / `ui_text_en.json`。
- 同步更新日志：`README.md` 新增 1.46 条目并更新 MOD 版本；`manifest.xml` 更新版本与简介；`docs/NEXUS_README.txt` 版本头更新至 1.46；重新生成 `docs/CURRENT_TEXT_READING.md`（v1.46）。
- 不改剧情、路线、选项、目标日、排期或结局；保留 1.45 及更早全部内容与修复。

不包含：Nexus 发布包、本地 `Mods/` 部署、路线图改动、GitHub 推送；未修改 Workshop 简介、标题或更新说明。

## 验证

- Release 编译（`dotnet build EleanorRomance.csproj -c Release`）：0 警告、0 错误。
- `tools/test_cg_night_flows.ps1`：全部 PASS（含立绘恢复、双角色表情、旧档与外部立绘兼容）。
- `tools/test_mother_portraits.ps1 -Managed 'B:\Probably Stolen_Data\Managed'`：PASS。
- `tools/test_cg_chapter_flows.ps1 -Managed 'B:\Probably Stolen_Data\Managed'`：PASS。
- `python tools/check_project.py`：通过（zh/en 各 3,160 键零缺失，`manifest.xml` 字符集校验通过）；四语言键集一致，`apply_ja_translations.py` 输出 3,160/3,160。
- `PortraitsHD/` 校验：115 条索引与 115 张 PNG 一一对应，全部为 1470×1070。
- `tools/scan_package.ps1`（PowerShell 7，对 `dist/workshop-1.46/EleanorRomance` 与游戏 Managed）：通过（扫描 1,809 个方法，`refused=false`、`findings=0`、`capabilities=[]`、`hardFlags=[]`、`pending=[]`）。
- Workshop 包：280 文件，154,064,643 bytes；DLL SHA-256 `C082E402D86914F7369E0860AE8F2A2DE9346909837996D8DBE66BD16C628F1F`；ZIP SHA-256 `336A5EB62BBEAD6ED6AB887721EE8250A9D1B243CDB6CFB6E29BCA1C40859259`。

## 发布状态

- 2026-11-29T03:10:41Z（北京时间 2026-11-29 11:10:41）以 content-only 模式更新原条目，`-KeepDescription`，未传 `-NotesFile`；Steam 返回 `k_EResultOK`，耗时 23.56 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 154,064,643 bytes，与本地包一致；`time_updated` 1795921841（2026-11-29T03:10:41Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）；简介 SHA-256 仍为 `88FFA20908973A0AE7BF9CFB3BC5D17D1658E27B54168C41C462FF4550C6A27C`，标题与简介未被修改。
- 证据：`dist/workshop-1.46/`（`release-files.json`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-after.json`）、`dist/EleanorRomance-1.46.zip`。
- Nexus 未发布；GitHub 未推送。
