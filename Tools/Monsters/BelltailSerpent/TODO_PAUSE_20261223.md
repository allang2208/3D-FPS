# 钟尾棘蟒（`BelltailSerpent` · T4 棘钟石碑广场 `HM_Theme_ThornBell`）暂停与待办台账（2026-12-23）

> **当前状态**：用户于 2026-12-23 暂停本项，认为新增动作偏粗糙，暂不导入 UE 5.8、不写 C++、不占 `Content/` 与 `AlwaysCook` 体积。以下为已落盘资产与后续续做清单。

## 一、已落盘成果（纯外置 F 盘与工具脚本，零污染 UE `Content/`）
- **不可变 Meshy 源模**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/MeshyRaw/Meshy_AI_Serpent_Spine_Mace_20261223_texture_remesh_quad.glb`（SHA-256 `97FD0FD93090C386C95FE5A6B95981EC9C0463930A14F1FF2B49690A3FDC9C63`）
- **概念设定与 Meshy 四视图**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/{Concepts,MeshyViews}/`
- **36 骨双向拆分骨架与 3 档 LOD（已通过用户验收，权重/回读零错）**：
  - 母版：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Rig/BelltailSerpent_Rig_V1.blend`
  - 3 档 LOD FBX：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/FBX/SK_BelltailSerpent_LOD{0,1,2}.fbx`（`183,527 / 82,584 / 33,031` tris，`max_inf=3 / unweighted=0 / bad_sum=0`，导入 UE 5.8 时按骨骼体 D 类规范维持 **Non-Nanite + 3-LOD + URO**）
  - 提取 PBR 贴图：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Textures/`
- **60fps 动作草稿集（15 条，Blender 阶段）**：
  - 动作母版：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Rig/BelltailSerpent_Anims_V1.blend`
  - 15 份 FBX 与事件契约：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/FBX/Animations/{A_Belltail_*.fbx,belltail_anim_contract.json}`
  - 核心制作脚本：`D:/FPS3D/FPSGAME/Tools/Monsters/BelltailSerpent/{build_belltail_rig.py,author_belltail_anims.py}`
  - 已收尾归档的中间产物（V1–V6 审查 GIF/截图、V2 审片 `.blend`、`.blend1` 及一次性渲染/探针脚本）：`F:/FPSGAMEData/trash/ArcaneShieldAndLoadbearerCloseout_20261223/` 与 `D:/FPS3D/FPSGAME/trash/ArcaneShieldAndLoadbearerCloseout_20261223/`（可逆清单元件见 `F:/FPSGAMEData/ArtProduction/ArcaneShieldAndLoadbearerCloseout_20261223/retired.json`）

## 二、后续续做待办（按顺序推进）
1. **[待精修] 动画质感重塑（优先解决“粗糙/程序感”）**：
   - 重点打磨 V6 新增 3 招（`TailGroundSlam` / `SonicShriek` / `CoilLunge`）及与 V2–V5 动作的整体有机手感；可考虑引入 **MotionBricks / HY-Motion 参考曲线或手调 Blender Graph Editor 关键帧精修** 替代纯解析参数曲线，确认所有攻击与受控动画达到高自然度后再放行导出。
2. **[待执行] UE 5.8 无头资产导入与物理资产构建**：
   - 导入 `SK_BelltailSerpent`（3-LOD Non-Nanite，禁用 Interchange FBX）至 `/Game/Monsters/BelltailSerpent/`，配置 3 张 PBR 贴图与深喉琥珀自发光材质；
   - 导入全套定稿 60fps `AnimSequence`；
   - 参考 `ChestSerpentPhysics.cpp` 构建多段 `CTF_UseSimpleAsComplex` 分段物理资产（高防青铜背甲、`throat_core` 2.0× 弱点球、`tail_hammer` 撞击体）。
3. **[待执行] 巨钟双向联动扩展（`AHedgeThornBell`）**：
   - 增加服务端回调与查询：`OnBellStruck` / `OnClapperImpact` / `GetSwingState`；
   - 在双石拱柱底增加近战可击打青铜索受击点，让近战流派可敲出逆向失谐钟声破防。
4. **[待执行] `ABelltailSerpentLord` + `UBelltailAnimInstance` C++ 接入与联机对齐**：
   - 实现 `IMonsterAIContract` 领主本体（免击倒 `IsMonsterKnockedDown() == false`、贴地定向击退 `GroundedPush()`、复用 `UArcaneGlassShieldComponent` 青铜共振膜、逆钟破防大张口弱点窗口）；
   - 实现客户端局部 `FSerpentTrailBuffer` 环形轨迹缓冲驱动后体 21 骨绕双柱 8 字穿梭（零额外网络复制、专服跳过骨骼求解）；
   - 绑定至 `UHedgeMazeProgressionSubsystem` T4 `HM_Theme_ThornBell` 刷怪与门闸，登记 `MonsterPreloadRegistry`、`MonsterCoreStats` 与 `Config/DefaultGame.ini` AlwaysCook。
