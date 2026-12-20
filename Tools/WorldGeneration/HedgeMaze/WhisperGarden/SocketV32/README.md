# T5 蒙纱界碑固定承座 · Socket V3.2

[工程入口](../../../../../Docs/Production/README.md) · [存储分配](../../../../../WORKFLOW.md#41-存储分配与文件操作边界)。只替换 hedgemaze_catalog.json 中 wg_bed 指向的固定底座。四个 HISM_WhisperSocket 实例共用，保持原位置、随机朝向及动态碑体局部坐标系。原版 M_WG_Bed 继续供中央拼花和路缘碎石使用。

## 制作与恢复

- 外置制作源为 F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/WhisperSocketV32/，含 SocketV32.blend、SM_WG_SocketV32.fbx 和派生材质的 radial_compiled.ush。
- 隔离宿主为 F:/FPSGAMEData/ArtProduction/HedgeMaze/20261219-WhisperSocketV32/。Before/ 保存原始目录与 R1 底座，正式包只取宿主 Content/Dungeons/HedgeMaze/WhisperSocketV32/ 下的网格与两种材质。其余目录为制作时的只读依赖副本，不回写到共享材质库。
- 环境变量 WG_SOURCE 指向源目录，WG_STAGE 指向宿主，WG_RECIPE 指向此脚本目录。工程根运行 stage.py 复制当前地砖与青铜依赖，Blender 后台运行 socket.py，末参数为源目录。以厘米导出，使用关闭 Interchange FBX 的 UE 5.8 隔离宿主和 D3D12 SM6 PythonScript commandlet 运行 import_ue.py。首建为新增节点接线，第二次构建沿用连接。阶段回执为 saved.json 和 import.log。
- R1 恢复只将 Content/ColdSteelData/hedgemaze_catalog.json 的 meshes.wg_bed 改回 /Game/Dungeons/HedgeMaze/WhisperGardenR1/SM_WG_Socket。不要整份覆盖其他并行的目录修改。原 R1 制作源、贴图和包保留。

## 材质与表面

16 块石料在 UV0 以整数格索引区分，格内横向沿圆弧，纵向从轴承指向外沿。扇面、边缘破损、法线和高度共享一次采样位置，位移限制在当前扇形石，消除跨砖串样。天气地砖 M_GW_HM_V6_FlagstoneRelief 派生成本地 M_WG_RadialFlags，沿用现有四种石纹、A24 高度、1.7 cm 视差、38 cm 微粒及地面雨湿参数。扇形切线随实例方向变换。内侧藏灰、崩口、表面磨耗按径向和砖边衰减。

M_WG_ThrustRace 复用 T4 青铜纹理套件，以 UV 分区区分磨光棱线、铜绿、深色接缝和矿物碎粒。原来浮在外缘的金属线改成嵌地灰缝。内圈最高 3.82 cm，原出尘口仍在 53 cm 半径、5 cm 高度。原地砖承担碰撞，固定底座仅负责外观。
