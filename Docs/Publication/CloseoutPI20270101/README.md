# FPSGAME 收束、观者和树精、手枪专项

2027-01-01。发布范围限本轮的制作、规则以及可归属的源码差分。UE 正式包、作者工程、商用原素材、私有 Excel、存档和移交目录留在项目实盘。Git 版本用于源码和流程交接，完整资产仍由项目本地的授权资料提供。

## 使用入口

- [收束工作流](../../../skills/fpsgame-storage-cleanup/references/closeout.md)与[分支核对](../../../skills/fpsgame-storage-cleanup/references/branch-checks.md)说明制作、保留和同卷移交。共享台账按[项目流程](../../Production/CloseoutWorkflow.md)管理。
- [沙鹰标准动作](../../../Tools/AssetHygiene/DesertEagle-B02-20270101/README.md)以 R12 七段母版和 R13 检视数据组装。需另有已核准的本机母版与纹理。独立重建和正式入口复取的两个分支均通过。
- [观者贴地](../../Monsters/watcher-ground-rootseer-v11-20261230.md)、[树精 V10](../../Monsters/rootseer-v10-motion-20261230.md)、[死亡木块](../../Monsters/rootseer-timber-fall-20261230.md)和[紫雾](../../Monsters/rootseer-violet-mist-20261230.md)沿用本机正式资源。已移交的 V11 到 V13 不能充当 V10 的重建输入。没有随此发布推送游戏包或二进制资产。
- M4 动态手套试点维持撤回，仅保留本机技术储备。未将储备接入仓库游戏模块。

## 手枪集成边界

远端尚缺少本机若干库存、动作与检查框架的前置修改。不能用本机完整共享文件覆盖不同基线。按已有的集成补丁方式保存 [27 个文件的变更](PistolIntegration.patch)，包含 6 个新文件，以及[输入和结果摘要](PistolSources.json)。补丁中的新增文件也须随对应的入口一起应用。

在与清单相符的专用集成目录里，以 UTF-8、LF 核对输入。先做 `git apply --check`，若基线或预期接口不同就按模块合并，禁止强制覆盖。已按每个文件改前的真实副本离线回放补丁，27 个结果按规范化内容逐项核对一致。远端的主线不自动启用补丁。

本地应用后的工程已按 V4.2 发布模块。原厂双持 36 组、主书副枪的单向限制、G18 弹鼓、Pit Viper 激光和隔离旧档均有本机分项凭据。满包分支覆盖 48 组、864 项断言。装备范围以本地台账为准，不能用上述记录推断 Git 单独检出即可运行、打包或通过画面验收。
