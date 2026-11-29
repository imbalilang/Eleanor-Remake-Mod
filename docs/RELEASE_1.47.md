# 1.47 高清立绘无损压缩

发布包保留 21 张 1470×1070 高清底图，94 张高清表情以变化区域和原位坐标保存。游戏在创建精灵前还原完整纹理。工坊打包、Nexus 打包和本地部署脚本共用同一导出器，打包端需要 Python 和 Pillow。美术源文件仍使用完整 PNG。

## 验证

- [1.47 ZIP](../dist/EleanorRomance-1.47.zip) 为 64,096,841 字节。较 1.46 减少 87,868,613 字节，降幅 57.82%。
- 从实际 ZIP 逐张解码，对比 1.46 和当前完整源图。94 张表情在 1470×1070 下 RGBA 有 0 个差异像素。像素单位、锚点、画布和各自中性底图的透明轮廓全部一致。
- 离线加载回归覆盖 115 张高清贴图、94 次中性与表情往返切换、自动和常规画质切换、旧格式加载及缺失差分回退。
- Release 编译、项目校验、表情和 CG 流程回归及原生 MOD 扫描通过。对齐结论来自离线加载回归和发布包像素比对。

[逐张校验数据](../dist/workshop-1.47/hd-portrait-check.json) · [柜台显示比例预览](../dist/workshop-1.47/hd-expression-switching-preview.png)

## 发布状态

- 2026-11-29T04:13:54Z（北京时间 2026-11-29 12:13:54）以 content-only 模式更新原条目，`-KeepDescription`，未传 `-NotesFile`；Steam 返回 `k_EResultOK`，耗时 8.03 秒。
- Steam Web API 复核：标题 `Eleanor Story Expand`；`file_size` 65,485,094 bytes，与本地包一致；`time_updated` 1795925634（2026-11-29T04:13:54Z）；条目公开（`visibility=0`）、未封禁（`banned=0`）；简介 SHA-256 仍为 `88FFA20908973A0AE7BF9CFB3BC5D17D1658E27B54168C41C462FF4550C6A27C`，标题与简介未被修改。
- 发布包：280 文件，65,485,094 bytes（ZIP 64,096,841 bytes）；DLL SHA-256 `37D8EB9CAEBAB5BF2C8CB4EC1F65C801AD84E95A4C7A7010108E2277427F0265`；ZIP SHA-256 `1949ADE561752FB48BA4D1A2A71C221AEA866395A86579739864F5D646306F38`。
- 重新打包复核：21 张完整底图 + 94 张无损差分，逐张还原与完整源图 0 差异；Release 编译 0 警告 0 错误；`test_cg_night_flows.ps1` / `test_mother_portraits.ps1` / `test_cg_chapter_flows.ps1` 全部 PASS；`python tools/check_project.py` 通过；原生扫描 1,812 个方法、0 findings。
- 证据：`dist/workshop-1.47/`（`release-files.json`、`publish-result.json`、`publish.log`、`native-scan.log`、`remote-after.json`）、`dist/EleanorRomance-1.47.zip`。
- Nexus 未发布；GitHub 未推送。

