# 独眼树精 · 死亡紫雾

[制作索引](../Production/README.md) · [枪口烟雾 V15](../Fluids/muzzle-smoke-v15-20260923.md) · [死亡碎片](rootseer-timber-fall-20261230.md)

## 材质与时钟

[树精死亡特效](../../Source/FPSGAME/Monsters/RootseerLordDeathFX.cpp) 的两次破裂沿用 `SM_RootseerLord_SporePlume` 和 `M_RootseerLord_SporeCloudVFX`。魔眼破裂时三团烟各持续 2.1 秒，砸地时六团烟各持续 2.9～3.8 秒。原来的延迟、上升、扩散、旋转、前 14% 淡入和最后 52% 淡出均由原生代码控制。[召唤眼破裂](../../Source/FPSGAME/Monsters/RootseerSummonedEye.cpp) 也使用第一段。技能二的持续孢子领域另用自己的材质。

紫雾使用 [枪口 V15 采样源码](../../SourceAssets/MuzzleSmokeV1520260923/SmokeDensity.hlsl) 和同一张 [Mantaflow 密度图](../../Content/Weapons/GunplayFX/T_MuzzleSmokeMantaflowV14.uasset)。图集为 8×8 格，使用红通道的线性覆盖率。材质把每团烟的 `Progress` 映射到流体动画，插值相邻帧，沿用 V15 的半像素边界和细烟丝提亮。两层错开的烟团绕圆周各铺三次，第三层细烟绕五次，共六次密度采样。厚处压暗、边缘带浅紫光，和树干或地面相交时在 16 cm 内柔化。原来的 `Opacity` 仍控制整团消散。未另加发射器、贴图、灯光或逐帧脚本。枪口材质、开火行为、树精腰藤和碎片物理均保持原样。

## 制作与回退

- D 盘的 [单材质制作入口](../../Tools/Monsters/RootseerLord/author_violet_mist_ue.py) 与 [原始制作脚本](../../Tools/Monsters/RootseerLord/step2_import_rootseer_lord_ue5.py) 共用材质接入函数。日常修改只用前者，经 V4.2 的 `Invoke-UEPython.ps1` 提交。后者包含历史全量重导入步骤。
- F 盘的 [着色器源](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord/VioletMist_20261230/DeathVioletMist.hlsl) 在制作时嵌入枪口采样函数。游戏只读取已保存材质及其引用。目标包为 [M_RootseerLord_SporeCloudVFX](../../Content/Monsters/RootseerLord/Materials/M_RootseerLord_SporeCloudVFX.uasset)，实盘在 `F:/FPSGAMEData/Content/Monsters/RootseerLord/Materials/`。
- [最终保存回执](F:/FPSGAMEData/ArtProduction/RootseerLord/VioletMist_20261230/material.json) 与 [D3D12 SM6 编译日志](F:/FPSGAMEData/ArtProduction/RootseerLord/VioletMist_20261230/compile_linked.log) 对应同一批次。初次创建贴图输入时曾触发中途编译，调整接线顺序后已用完整材质重新编译并保存，末批未出现材质编译警告。未启动游戏、PIE 或画面验收。
- 旧材质和试验文件已移交同卷 trash，见[收尾记录](../Production/Closeout-PI-20270101-1556/README.md)。
