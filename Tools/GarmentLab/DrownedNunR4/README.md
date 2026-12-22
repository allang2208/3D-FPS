# 溺亡修女 R4 · 穿衣游戏网格

[统一制作入口](../README.md) · [最终版本和恢复输入](../../../SourceAssets/DrownedNun/Final_R16.md)

用本批缝合输出目录作为 HighSource，或从归档清单恢复原高模交接组。原始面数记录保留在 [R4 指标](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DrownedNun/Garment_R4/Author/release_metrics.json)。

## 生产流程

1. [common.py](common.py) 使用 R3 穿衣 GLB 的实际索引缓冲。预算排除碰撞人台、未显示的身体区域及物理代理。这里要求 R3 的实际材质顺序和打包约定，不能直接替换其他角色输入。
2. [legs.py](legs.py) 保留面部、双手和脚部形状，对隐藏在长袍内的腿部用实模截面重排网格，踝部与原截面缝合。新腿部 UV 使用穿衣版的空闲区域，通过原三角形的 UV 和切线框架回投皮肤。仅 R4 穿衣体排除原版重合的三对反向薄面，修复一处共线连接。完整体仍在 R1。
3. [panels.py](panels.py) 按空间弦误差、裁片边界、关节和主要褶皱选择连续环线。[assemble.py](assemble.py) 独立重建 14 个布面分区，保留裙摆两道内翻边与原有 UV 落点，插值装饰与权重。模拟面不随显示面缩减。第一遍只输出投射控制体。
4. [capture.py](capture.py) 采集两版的面角切线坐标系，把 R3 金线和绣片按实际位置投射到头纱图集。[bake.py](bake.py) 把原法线还原至物体空间，再按 R4 切线基底表达，局部 4 倍线性超采样还原刺绣的颜色、凹凸、粗糙和金属属性。真实下垂部件、花扣、吊环、79 颗念珠和十字架保留立体。重新封装 Blender 和带内嵌纹理的 GLB。
5. [binding.py](binding.py) 基于裁片行列建立六块显示布面至各自代理三角形的重心坐标、局部偏移、ClothPin 与 MaxDistanceNormalized。使用 Blender 局部坐标，以部件、静止点和拓扑关联导入副本，不能假定 FBX 未拆点。这些数据供后续制作，尚未生成 UE 绑定。[levels.py](levels.py) 从母版独立派生四档整身 FBX，每个 LOD 用同名四材质槽。只细分或简化自己的网格副本。低档按部件取舍散丝、绳边和铃坠。
6. GLB 采用 Body + 3 组衣料，外接 PBR 使用各文件夹的 BaseColor、NormalGL、ORM。UE 衣料优先 NormalDX，身体为 NormalGL。干湿端点、16 位高度、腔隙、厚度及 Fabric 沿用 R3 约定。Blender 导出合并贴图时提示使用首个纹理采样器，本批贴图采用一致的平铺与插值方式。输出日志中的临时控制体跨盘相对路径、扩展缓存写入提示不影响最终内嵌资源。
