# COD 快速投掷物系统（XM-108 / M-440 / M-84X）、F6 物品搜索框与收尾加固发布（`ThrowablesSystemCloseout_20261217`）

本批公开在 `origin/main`（`c4535d99e`）基础上，严格遵循 `WORKFLOW.md §4 & §8`，通过临时独立索引（零触碰主工作区与并行会话暂存区、零夹带并行未发布改动）发布本阶段全部可复现源码、配置、制作/导入脚本、4 处领域 SKILL 沉淀与 **809 份 / 481.76 MiB** SHA-256 退役清理：

1. **COD 快速投掷物核心系统与三弹种全链路（`Source/FPSGAME/Weapons/Throwables/`）**
   - **1P 120fps GMod 重定向与刚性握锁**：完整解析 Source MDL v49 + `STUDIO_DELTA` 自动待机微抖层（V13 11 条 + V14–V16 5 条手持待机/行走/冲刺/收放，共 16 条 120fps 动画）；`UThrowableArmsMeshComponent` 实现单时钟、惯性先算后采样、`FinalizeBoneTransform` 刚性 `hand_r → WPN_root` 锁与五次缓动 `CapturePoseBlend`，彻底消除换装/转镜浮动错位；V9 裸手 `align_elbow_to_hand` 收敛腕部尺桡偏折至 `~8.7°`。
   - **COD 拔栓「卡肉力量感」与双段震屏**：`MapPinPullClipTime` C1 单调 `0.20×` 卡阻蓄力 → `2.20×` 爆发弹脱曲线精准踩齐 `S_XM108_PinPull.wav` `0.140s` 音峰，叠加等长肌力微颤、牛顿第三定律右臂抽弹回冲、`5.5 mm` 拉环爬出与客户端专属 `UThrowablePinStrainCameraShake` + `UThrowablePinPullCameraShake`。
   - **双模式交互与 1:1 弹道一致**：快捷栏（1–0）点按速投 / 长按出 `FPSMagicPreview` 红线抛物线+落点环+首次弹跳预览；背包右键进入未拔销手持待机（左键点按速投/长按红线/右键插销取消/滚轮及所有占手动作自动放下），同步隐藏 1P/3P 枪械镭射与手电；预览与实弹统一 `RangedAttackQuery::SweepSingle(..., ECC_Visibility)` 且脱手拉环/握片设 `PhysicsOnly`，彻底根治凭空近距被挡。
   - **三弹种权威玩法与 3A 客户端特效（专服零视听开销）**：
     - **`XM-108 破片手榴弹`（`ue_xm108_frag_grenade`）**：精神（主）+敏捷（副）成长魔法伤害（`120 + 精神×9 + 敏捷×4`，玩家波及 45% + 击退），3A 爆闪/马赫波/贴地雾浪/黑烟/32 枚 ISM 破片（`AXM108ExplosionFX`）。
     - **`M-440 铝热燃烧弹`（`ue_m440_incendiary_grenade`）**：撞击硬表面即爆 + 解耦 `IgnitionOrigin/GroundOrigin` 9 m 贴地防悬空火海；保留 V1 统一 `NS_MeteorGroundFireR8` 火海 + `MoltenDisc` + `ADemolisherScorchMark` + 48 ISM 火星，搭配 V2 完整 XM-108 级浓烟与末段焖烧缓散（`AM440IncendiaryFX`）。
     - **`M-84X 震撼弹`（`ue_m84x_stun_grenade`）**：`7.2 m` 无遮挡 `3.0s` 权威眩晕（`EMonsterTrait::Humanoid` 类人怪物 `+1.0s` 至 `4.0s`），3A 三平面星芒/超音速穹顶/银白烟浪/朝向视线门控白屏闪盲与耳鸣（`AM84XStunFX`）。
2. **F6 物品生成器实时搜索框（`DevelopmentItemPicker.{h,cpp}`、`DevelopmentPanelWidget.{h,cpp}`、`DevelopmentPanelTools.cpp`）**
   - 支持名称/分类/子类/ID 多词实时检索、匹配排序与计数、回车展开、`Esc` 清空且聚焦输入时不误触 Y 键击倒；持久成员 `UPROPERTY(Transient) FEditableTextBoxStyle ItemSearchStyle` 根治 UE 5.8 `UEditableTextBox::SetWidgetStyle` 悬空栈指针崩溃。
3. **收尾全景自检与 P0 联机 / 音频 / 资产 / 性能加固（2026-12-17）**
   - Guest 权威扣弹即时 `NotifyWarehouseUpgradeCommitted()`；`bRepHandheldVisual / RepHandheldKind / bRepThrowActive` 持久化复制补齐晚入 3P 手雷与远端队友 3P 镭射/手电隐藏；`ServerBeginThrow/ServerReleaseThrow` 重入与 NaN 校验；阵亡殉爆改为 `bMartyrdomDrop=true` 脚边落地；晚入客户端跳过 `Elapsed > 0.65s` 过期瞬爆；GC 根常驻 `ThrowableAudio::GetBlastAttenuation()` / `GetFoleyAttenuation()` 覆盖全 3D 音效衰减；飞行弹关 VSM 阴影与客户端空转 Tick、补齐 `AddInstanceComponent / OwnedMIDs`。
   - 修复 3 份 UE 导入脚本 `auto_compute_lod_screen_size` 静默异常，全 6 份 3-LOD 网格实测落盘 `[1.0, 0.34, 0.14]` 并冷重载复检；9 张手雷 PBR 贴图无损收敛 `2K/2K/1K`（峰值显存 `~108.0 → ~26.0 MiB`，净省 `~82.0 MiB / -75.9%`）。
4. **领域 SKILL 沉淀（4 处）与 SHA-256 退役清理**
   - 新增 [throwables-cod-quickthrow-and-fx-contracts.md](../../../skills/ue5-weapon-workflow/references/throwables-cod-quickthrow-and-fx-contracts.md)（登记于 `skills/ue5-weapon-workflow/SKILL.md`）
   - 新增 [throwables-gmod-retarget-and-pinpull-tactile.md](../../../skills/ue5-fps-arms-animation/references/throwables-gmod-retarget-and-pinpull-tactile.md)（登记于 `skills/ue5-fps-arms-animation/SKILL.md`）
   - 更新 `skills/ue5-multiplayer-netcode/SKILL.md`（新增第 45 条投掷物联机/专服/衰减铁律）
   - 更新 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`（补录 UE 5.8 Python 无头改 LOD 屏占比与先保存 `Texture2D` 再加载 `StaticMesh` 防 Win32 Error 32 暗坑）
   - 退役清理摘要见 [cleanup-summary.json](cleanup-summary.json)：同盘移入 `trash/ThrowablesSystemCloseout_20261217/` 共 **809 份 / 481.76 MiB**（D 盘 18 份 / 24.59 MiB，F 盘 791 份 / 457.16 MiB，`sha256_mismatches=0`，清除 120 个空目录），完整逐文件 SHA-256 清单持久化于 `F:/FPSGAMEData/ArtProduction/StorageLayout/ThrowablesSystemCloseout_20261217/cleanup-manifest.json`。

---

## 本机二进制资产、编译校验与恢复边界（不随公开源码推送）

- **正式 UE 5.8 资产（F 盘 `Content`，`DefaultGame.ini` 100% AlwaysCook 覆盖 `/Game/Weapons/Throwables`）**：
  - 全目录 76 份资产（`SM=21, TEX=15, MAT=15, SFX=9, ANIM=16`），全量 Non-Nanite 规范分层，6 份 3-LOD 网格屏占比 `[1.0, 0.34, 0.14]`，9 张手雷 PBR 收敛 `2K/2K/1K`（回执 `F:/FPSGAMEData/ArtProduction/Throwables/CloseoutAudit_20261217/throwables_closeout_asset_opt_receipt.json`，`status=PASS`）。
  - UI 1×2 透明图标 PNG（D 盘 `Content/ColdSteelData/Icons/ue_{xm108_frag,m440_incendiary,m84x_stun}_grenade.png`，按 `.gitignore` 留本机）。
  - 密集 120fps 动作样本 JSON（D 盘 `SourceAssets/Weapons/Throwables/Clips/A_Throw_*.json`，按 `.gitignore` 留本机）。
- **保留的本机可编辑制作源（F 盘）**：
  - `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Throwables/{XM108Frag,M440Incendiary,M84XStun}/{*_V1.blend,*_cad_meta.json,*_export_manifest.json,FBX/*,Textures/*,VFX/*,Audio/*,Reference/*}`
  - `F:/FPSGAMEData/ArtProduction/Throwables/{CODQuickThrow_V1,XM108Frag_UE5_20261216,M440Incendiary_UE5_20261216,M84XStun_UE5_20261216,CloseoutAudit_20261217}/*receipt*.json`
- **编链校验与运行状态**：
  - `FPSGAMEEditor Win64 Development` 零错编链写入 `Binaries/Win64/UnrealEditor-FPSGAME.dll`（`2026-12-17 14:00:57`，`84,551,680 B`，`BUILD_EXIT=0`，`STALE=0`，日志 `Saved/BuildEditor/throwables-closeout-audit-20261217.log`）。
  - `runtime_tested=false`，未启动交互式 UE/PIE；NAS 备份待纳入常规备份批次。

---

## 与 `origin/main`（`c4535d99e`）并行基座边界说明

为严格保证公开 `origin/main` 零夹带并行会话未发布改动（如 `FPSGAMECharacter` 多文件拆分、新手教程/饮品扩充与矿洞 `treasureVault` 随机事件套件等），本提交基于 `origin/main` 独立索引仅合入 100% 属于本轮的新建文件、纯本轮修改文件及精确手术重放的共享文件增量；下列依赖本机未发布并行宿主结构的 8 份壳体挂点已登记精确 SHA-256 于 [Integration/host-integration-manifest.json](Integration/host-integration-manifest.json)，待对应并行基座合入 `origin/main` 后零冲突合流：
- `Source/FPSGAME/FPSGAMECharacter.cpp`、`FPSGAMECharacterInput.cpp`、`FPSGAMECharacterReloadInput.cpp`、`FPSGAMECharacterActionAvailability.cpp`
- `Source/FPSGAME/FPSGAMEPlayerController.cpp`、`Source/FPSGAME/UI/ColdSteelCrosshair.cpp`
- `Source/FPSGAME/Dungeons/DungeonRandomEventNode.cpp`、`Source/FPSGAME/Dungeons/DungeonEventSettlementAudit.cpp`
