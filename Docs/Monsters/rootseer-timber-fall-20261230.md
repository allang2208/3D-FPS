# 独眼树精 · 死亡断枝与根茎散落

[制作索引](../Production/README.md) · [本轮前的 V10 动作与腰藤](rootseer-v10-motion-20261230.md) · [制作记录](F:/FPSGAMEData/ArtProduction/RootseerLord/TimberFall_20261230/)

## 散落与贴地

旧根簇把相互分开的根茎放在同一个刚体中，一根着地时其余根茎可能停在半空。旧版的盒形碰撞还会跨过枝杈之间的空隙，满 3.2 秒就会停止模拟。

- [切分脚本](../../Tools/Monsters/RootseerLord/author_timber_fall.py) 取自原版七份断枝源模型。按连通区域取出 5 根冠枝、2 种树皮、4 根根茎和 6 根细枝，沿每件的长轴分段生成 2～4 个凸包。以体积或薄片面积估算质心与质量，保留原有 UV 和死亡材质。近景与远景两级模型共用碰撞。
- [死亡表现入口](../../Source/FPSGAME/Monsters/RootseerLordDeathFX.cpp) 沿用两次破裂事件。魔眼破裂时抛出 2 块树皮，砸地时再弹出 5 根冠枝、3 块树皮、4 根根茎、6 根细枝。按骨骼姿态定位枝条，避免继承断裂瞬间的骨骼缩小。保留活体 V10、腰藤、留在地面的根座、原死亡动作和战斗逻辑。
- [碎片物理](../../Source/FPSGAME/Monsters/RootseerTimberPhysics.cpp) 用 Chaos 重力、连续碰撞检测、摩擦和低回弹。碎片仅在客户端或本地表现，不同步位姿，不干扰角色、视线查询或寻路。碎片互不阻挡。失去刚体或长时间无支撑却停滞时，改用重力积分与分步接触探测。
- 刚体低速后按凸包底部多个方向取点，要求世界表面可承重且法线朝上。连续约 0.42 秒有支撑才收尾，最多修正 1.2 cm 的接触间隙。固定地面停用模拟，可移动地面记录组件或具体地砖实例，支撑移动或消失时恢复下落。17～22 秒为特效清理寿命。

## 制作与恢复

- D 盘工程下的 [导入脚本](../../Tools/Monsters/RootseerLord/import_timber_fall_ue5.py) 通过 V4.2 无界面制作入口运行。生成的 [断枝参数表](../../Source/FPSGAME/Monsters/RootseerTimberPieces.inl) 由切分脚本同步写入。原始 FBX 位于 `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord/Exports/DeathDebris/`，原切割位置由 [原始回执](F:/FPSGAMEData/ArtProduction/RootseerLord/V1_RigAndBaseMotion/death_debris_receipt.json) 提供。
- [源目录](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord/TimberFall_20261230/) 保留 `TimberFall_CM.blend`、两级 FBX 与 `pieces.json`。游戏内路径为 `/Game/Monsters/RootseerLord/DeathDebris/TimberFall/`，对应 [F 盘正式资产](F:/FPSGAMEData/Content/Monsters/RootseerLord/DeathDebris/TimberFall/)。
- [逐件保存回执](F:/FPSGAMEData/ArtProduction/RootseerLord/TimberFall_20261230/import.json) 记录 17 个静态网格包和 51 个凸包，原尺寸质量估算为 0.0893～3.6853 kg。[无界面导入日志](F:/FPSGAMEData/ArtProduction/RootseerLord/TimberFall_20261230/publish_headless.log) 对应成功批次。未启动游戏或 PIE，未进行画面、玩法或联机测试。
- [FPSGAMEEditor 最终回执](F:/FPSGAMEData/ArtProduction/RootseerLord/TimberFall_20261230/build_final.json) 复用 V4.2 完成时核对通过的批次 `0639342265572785753-7fc56db9892c4fc4a3c519af7e83b228`。原批次实际链接了模块，本请求未重复链接。早期 `build.json` 因并行修改失效。
- 旧源码快照和中间导入日志已移交同卷 trash，见[收尾记录](../Production/Closeout-PI-20270101-1556/README.md)。
