# 1911、Pit Viper、沙漠之鹰、G18 第二次收尾复查

从[制作目录与功能索引](../../Docs/Production/README.md)进入，按[存储规则 4.1](../../WORKFLOW.md#41-存储分配与文件操作边界)区分正式资产和工作文件。正式工程 D:/FPS3D/FPSGAME，正式内容 F:/FPSGAMEData/Content。接续[上轮收尾](../PistolCloseout_20261218/README.md)、[快速近战](../PistolMeleeR2_20261219/)和[Viper 与手套](../ViperAndGloves_20261219/)。

[数据摘要](../../Work/PistolNetCloseout_20261219/summary.json) · [逐件模型与纹理表](../../Work/PistolNetCloseout_20261219/models.md) · [UE 回读原始值](../../Work/PistolNetCloseout_20261219/drop_cold.json) · [手套视角采样](../../Work/PistolNetCloseout_20261219/visibility.json) · [恢复版 PistolNetCloseout_20261219](F:/FPSGAMEData/ArtProduction/PistolNetCloseout_20261219/)

## 联机和动作

- [快速近战命中](../../Source/FPSGAME/Skills/QuickCombatContact.cpp)按实际出击侧取物品实例。副手独立近战取左手，双持与探针共用交替手序。G18 客户端命中预表现与其他单持手枪一致。服务端继续校验角色、装备组合、动作序号、时限和已命中目标。未改判定范围、伤害、后坐力、稳定性、震动或卡肉参数。
- [角色动作](../../Source/FPSGAME/Characters/FPSPlayerBodyActions.cpp)和[网络采样](../../Source/FPSGAME/Characters/FPSPlayerBodyNetwork.cpp)保留手枪近战的实际速率。G18 远端开火遇到消音状态尚未同步时，沿用有时限的事件队列等待同一实例的装备更新。
- [第三人称弹匣](../../Source/FPSGAME/Characters/FPSPlayerBodyPistolMagazine.cpp)和手腕动作按实际弹匣规格使用 X13 原生出匣与入座时间。独左空仓读取本手换弹起始值，沙鹰右手单持进入原有单持分支。跨视角每次释放记录共用，旧实例不能触发新枪的掉匣，晚到的表现不补造已经释放的弹匣。Viper 双手接匣动作与沙鹰普通单持保留旧匣。独立左右手仍允许同时换弹，通用单持掉匣不读取双持进度。专服跳过掉落视觉物理。
- [服装组件](../../Source/FPSGAME/Characters/FPSModularOutfitComponent.cpp)在恢复裸臂前排除第三人称武器副本。正式 [modular_outfits.json](../../Content/ColdSteelData/modular_outfits.json) 补入 Kaitlin 的 7 个 1911 与沙鹰映射，两套角色现在均覆盖清单中的 16 个手枪骨骼网格。
- [动作及声音清单](../../Work/PistolNetCloseout_20261219/inventory.json)列出 16 种有序双持组合。450 条动作、175 条声音路径均存在且有直接打包目录覆盖。60 个近战 R2 动画包与发布哈希一致，骨架非空、时长 1.3 秒。Gunplay 16 支长枪 32 条和四款手枪 38 条标定均有对应文件和 C++ 标定表路径。

## 性能与模型

- 联机发射和换弹读取当前槽位，省去按发复制角色资料。双持换弹只取一次弹匣配置，快速近战按动作标志判断，免去逐帧遍历片段表。保留命中震动尾帧，停止结束后的额外镜头刷新。专服跳过新增独左近战片段。
- 仅对本对话手枪及相关衣物进行模型回读。111 个网格均未开启 Nanite。骨骼体、跟随手部移动的零件和含特殊材质的附件沿用项目 LOD 策略，16 个武器骨骼体为 4 级，33 个服装骨骼体为 3 级。62 个静态网格中 38 个为 3 级、15 个为 4 级。单级保留项为 7 个未被当前选择路径使用的旧版 1911 配件和装配视图里 508、700 面的沙鹰小件。
- 本轮只改动 [4 个第三人称落匣包](../../Work/PistolNetCloseout_20261219/published.json)。/Game/Weapons/DualPistolMagazineDrop20261022 下 G18 左右各 1882 → 904 → 404 面，Viper 左右各 1052 → 504 → 226 面。保留 LOD0 面数、材质、碰撞计数和 MagazineExit 位置、旋转及缩放。编辑器包合计增加 18,684 字节。独立盒碰撞、8 秒寿命、每角色最多 16 件，新增 45 米显示剔除，关闭光追可见性、距离场、动态间接光和贴花。
- 219 张关联纹理中 217 张允许流送。长边 4096 的有 90 张，另有 4 张 Jason 共用 8192 纹理。两个 NeverStream 项为 1024 的共享标识纹理和 4×4 中性法线。流送资格与几何统计无法推导实际帧率、显存峰值或首次装备延迟。

## 构建、证据与恢复

- FPSGAMEEditor Win64 Development 最后链接于 2026-12-19 14:23:25，BUILD_EXIT=0，STALE=0。核对了[此次 19 个源文件](runtime_files.txt)和相应编译产物。无头命令 -ThirdPersonIdleAndGloves -Mode=gloves -Body=both -PistolHands 记录 Jason/Kaitlin × 套装/仅手套 × 四把手枪，5 个视角状态共 80 个采样，手套可见性与分段检查无异常。另检查 12 组 G18 时点、4 组 Viper 落座、16 组 Viper 落匣规则和 4 组沙鹰左右手分支。
- runtime_tested=false。没有运行交互式游戏、PIE、联网主客机或专服，没有打包或 GPU 采样。建议优先实机验证双枪同时换弹中途换视角、客机切换消音器和弹鼓后连续射击、弱网和中途加入时的混搭近战及手套显示。
- 恢复目录的 Before 和 Release 保留本次源码、配置及四个模型包，Recipe 保存脚本，Receipts 保存差异、读数和构建记录。源码与配置按 changes.diff 选择性合并，仅恢复与 published.json 哈希对应的模型。Stage 是隔离副本。inputs.json 里的 missing 是扫描包内原始字符串得到的候选项，包含目录及片段，实际加载结果以 drop_cold.json 的 errors 和具体清单为准。


[本轮发布与归档说明](../../Docs/Publication/PistolPublication_20261219/README.md)列明后续移入 trash 的预览和隔离副本。历史回执保留原路径，重建时可查逐文件清单。
