# 魔眼菌丝树精 · V10 二阶段动作和腰藤跟随

[制作索引](../Production/README.md) · [V10 恢复依据与原问题](rootseer-v10-restore-20261230.md) · [本批制作与检查记录](F:/FPSGAMEData/ArtProduction/RootseerLord/V10Motion_20261230/)

## 保留范围

继续使用 `/Game/Monsters/RootseerLord/Meshes/SK_RootseerLord` 和 `SM_RootseerLord_AnchoredRoots`。保留 V10 枝条、缠绕、原有收根比例和生长顺序。未合并网格，未加树皮套筒、骨骼或形态键。原本体、根系、骨架、物理资产、两份原材质和七份动作共 13 个包的 SHA-256 全部与[改前](F:/FPSGAMEData/ArtProduction/RootseerLord/V10Motion_20261230/base_assets.json)一致。[逐包记录](F:/FPSGAMEData/ArtProduction/RootseerLord/V10Motion_20261230/asset_preservation.json)

## 二阶段表现

- [动画求值](../../Source/FPSGAME/Monsters/RootseerLordAnimInstance.cpp) 在原动作和技能混合后固定腰口，消除浮空控制骨的整身漂移。将倾斜和水平瞄准拆开，水平朝向不乘扎根进度，眼球使用同一朝向。腰部小幅倾斜予以保留，大幅反应逐渐过渡到上段树干和枝冠。5° 是倾斜幅度的渐近值，不限制 360° 转向。死亡保留原破裂时序，扎地支点保持稳定。
- [受击和控制](../../Source/FPSGAME/Monsters/RootseerLordMonster.cpp) 沿用战斗组件原有的打断和受控事件。扎根后先接 0.17 秒受击，若持续受控再混入眩晕循环。未改伤害、控制时长、攻速、命中判定、AI、回血或网络字段。
- [扎根时钟](../../Source/FPSGAME/Monsters/RootseerRootEntangle.cpp) 同步本体和地根的初始下沉，按原扎根总时长的 46% 触地，之后根脚保持固定。[腰藤跟随](../../Source/FPSGAME/Monsters/RootseerWaistMotion.cpp) 只在骨骼最终求值后读取一次腰口姿态。保留最终倾斜和位移，移除水平瞄准转角。悬根低端抵消多余位移，原本相邻的两层沿同一曲线弯曲。专服不创建表现材质。
- 在 `/Game/Monsters/RootseerLord/Materials/` 增加两个独立动画材质。地根用 [M_RootseerLord_WaistFollow](../../Tools/Monsters/RootseerLord/v10_pose_waist_material.py)，本体仅在扎根后切到 [M_RootseerLord_HangingFollow](../../Tools/Monsters/RootseerLord/v10_hanging_follow_material.py)。两者从原材质复制，仅更改顶点位移，保留原纹理、眼部和菌丝发光、破土效果。按根系自身坐标在 88～154 cm 渐变，低于 88 cm 不跟随躯干倾斜。44～100 cm 的初稿在低精度根系出现局部翻面，已用[配对修订脚本](../../Tools/Monsters/RootseerLord/v10_publish_contact_profile.py)同步修正。[最终保存回执](F:/FPSGAMEData/ArtProduction/RootseerLord/V10Motion_20261230/profile.json)

## 实际结果

[UE 动作采集](../../Tools/Monsters/RootseerLord/v10_sample_waist_ue5.py) 使用[编辑器专用采样入口](../../Source/FPSGAME/Monsters/RootseerWaistAuthoring.cpp)在临时世界驱动原生动画节点。D3D12 SM6 载入正式资产，读取每帧骨矩阵及动态材质参数。基线采用同一组输入和原 V10 转向、跟随表达式。原版 60 Hz 共 2026 帧。新版 24、60、120 Hz 分别为 808、2026、4052 帧，合计 6886 帧。动作包括半扎根绕背、背后受击、眩晕转激光、连续两圈转身、急转再受击、反向甩冠、召唤、缠绕、反向激光、待机和死亡。[采样回执](F:/FPSGAMEData/ArtProduction/RootseerLord/V10Motion_20261230/capture.json) · [计算脚本](../../Tools/Monsters/RootseerLord/v10_waist_metrics.py) · [逐动作指标](F:/FPSGAMEData/ArtProduction/RootseerLord/V10Motion_20261230/metrics.json)

|60 Hz 对照|原 V10|调整后|
|---|---:|---:|
|扎根绕背最大单帧水平转角|111.84°|2.29°|
|扎根绕背魔眼最大单帧位移|52.25 cm|2.27 cm|
|背后受击腰部支点最大偏移|19.28 cm|小于 0.01 cm|
|背后眩晕腰部支点最大偏移|41.44 cm|小于 0.01 cm|
|连续两圈转身最大单帧水平转角|4.09°|4.00°|

### 扭曲和穿插的判读

[三角面回放](../../Tools/Monsters/RootseerLord/v10_contact_replay.py) 使用 UE 导出的真实权重、索引、分级网格及运行参数。每个姿态和同朝向、未加额外弯曲的 V10 收根形状对照，以保留造型固有的交叠。检查四组常用本体与根系 LOD 配对各 107 帧，共 428 组。另对 4 × 3 全部组合各抽取 14 个动作极值，共 168 组，和前一组有重复。首轮固定每点 4 个权重的采集无法覆盖所有 LOD，最终按各级实际的 4、6、7、8 个影响上限重新采集。

- 受检的腰部、根系有效三角面均未检出翻面。法线比较排除面积不超过 0.05 cm² 的退化或极小三角面。三档时钟下，落地后根骨原点均无位移。1078 个共用位置的数学跟随误差上限约 0.011 mm，此值不代表三角面穿插深度。
- 原有嵌合处仍会改变部分相交三角面对。对较大变化、每帧最明显的接触及新接触的独立网格部分，用 15 个外向方向做遮挡抽查。近景最高精度的背后受击、眩晕和连续两圈转向未检出外侧可见的新独立枝条接触。并非所有组合都无接触。新增独立接触中，外侧可达样本在动作前的最大间距为近景约 0.39 mm、全部受检组合约 0.98 mm。沿已有交界线变化的三角面，外侧可达样本对应的最大原间距约 6.16 mm，位于低精度模型。这些间距不能当成穿入深度。
- [四组常用精度](F:/FPSGAMEData/ArtProduction/RootseerLord/V10Motion_20261230/contact.json) · [全部精度配对](F:/FPSGAMEData/ArtProduction/RootseerLord/V10Motion_20261230/lod_pairs.json)。三角面回放针对稳定扎根后的腰根接合，生长阶段使用骨骼、材质参数及支点轨迹检查。此轮没有画面截图、实机玩法、场景遮挡或联机测试。临时角色在装配前有眼部挂点查询警告，装配后两路均读到了眼部变换和相应网格。

## 接入和恢复

[最终 Editor 构建回执](F:/FPSGAMEData/ArtProduction/RootseerLord/V10Motion_20261230/build_final.json) 为真实编译链接发布。代码和工具从 D 盘工程运行，Content 实盘为 F:/FPSGAMEData/Content。

临时采样已按[同卷移交记录](../Production/Closeout-PI-20270101-1556/README.md)收拢。需要新样本时由采集入口重新生成，不把旧采样当作制作输入。
