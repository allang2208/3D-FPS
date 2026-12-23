# 秘陵祭卫重铠 · 祭师守卫

当前版本为 Stage5Lord。游戏内使用 Stage4AttacksR9，分件交付使用 Stage2R9。[正式包与恢复说明](../../Docs/Publication/PriestessGuardLord20261223/README.md)

## 可编辑源

[造型概念](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261222-PriestessGuard-ArmorConcept/PriestessGuard_Armor_Concept_V3.jpg) · [三视图](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261222-PriestessGuard-ArmorConcept/PriestessGuard_Armor_Turnaround_V3.jpg)

- [定稿高模](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage2R8/PriestessGuard_Jason_R8_HP.blend) · [分件低模](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage2R9/PriestessGuard_Jason_R9_LP.blend) · [独立长戟](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage3Halberd/Halberd/PG_Halberd.blend)
- [持戟母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage4AttacksR9/PriestessGuard_Attacks_R9.blend) · [动作查看工程](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage4AttacksR9/PriestessGuard_Attacks_R9_Studio.blend) · [GLB](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage4AttacksR9/PriestessGuard_Attacks_R9.glb)
- 在 Blender 切换材质预览，Studio 文件用场景菜单选择动作，空格播放。主文件用动作编辑器选择 `PG_` 动作。显示和模拟层分开保存。图片使用相对路径，移动时保留相邻源目录。

## 保留的输入

- 旧高模 V3 为接手前的参考原件。R8 高模使用 R5 刺绣、R7 钢面划痕和 ShadowWidow 的授权布料图。保留 R5 纸样、R7 躯干四件及碰撞、R8 盔部和 R7/R8 材质。R8 低模仍是 [R9 组装脚本](../../Tools/PriestessGuardSet/Stage2R9/assemble.py) 的原生骨架与对照层输入。
- R9 分件保留 Authored、Binding、Drape、Maps 与三档简化数据。手套保留分指甲，锁甲护颈权重渐变。减面先运行 Stage2R9/compile.cmd，再运行 simplify.py、Blender assemble.py、rebake.py、Blender pack.py。工作目录中的 DLL、面角采样和 Registered.blend 可按这些步骤生成。
- [定稿选型与握持](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage4AttacksR9/selection.json) 保留待机 02、眩晕 08（第二组第 04）、移动 02、受击 01、击倒 04、起身 01。死亡复用击倒。冲刺保留原选奔跑 01 的上身来源，腿部使用 Jason Jog Fwd 的 [原始轨道](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage3GuardR7/JasonRun.json)。定稿握持为左手在前、掌心向上，右手在后、掌心向下。
- 持戟角色使用 Stage4AttacksR9 下的 Authored、Anim60、Attacks、Halberd、Drape、FX 和 States.json。重建查看工程用 Stage3GuardR2/package_pair.py 加 `--attacks --recover-r9`，Blender 加 `-- studio --attacks --recover-r9`。历史目录名指复用的工具，不需要恢复旧的动画成品。
- [清退记录](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/Retirement/plan.json) 保留旧版说明、演示和每个阶段的原路径。当前清退不涉及正式 Content。
