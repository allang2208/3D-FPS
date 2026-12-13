# 矿洞三大首领与怪物收尾发布（`MineBossesCloseout20261213`）

本批公开本次连续开发完成的矿洞地牢三大核心首领与死亡/音效升级、全景联机/专服/性能/LOD 12 项 P0 收尾加固、2 处领域 SKILL 沉淀与 128 份 / 194.70 MB SHA-256 退役清理（严格遵循 `WORKFLOW.md §4 & §8`，基于 `origin/main` 独立发布，零夹带并行会话未发布改动）：

1. **魔晶构造体（`AMagicCrystalConstructBoss`）双阶段隐藏首领全链路**
   - 一阶段不可移动/全免疫山状魔晶堆（50% 血量爆裂切二阶段）+ 二阶段 1.25× 悬浮魔晶人形首领（胸口核心远射暴击、10 s 紫色魔法阵 250 ms 连射魔晶锥、巨型扩散冰晶/魔晶领域、召唤 2 只破土魔晶蜘蛛配黑烟、3× 魔晶巨剑非匀速抬斩+提前量+蓝色灼烧地痕、3 波落石、2 s 共享内置 CD 与全攻击提前量系统）。
   - 接入随机地牢隐藏首领与「折断的晶牙匕首」复原事件强制刷新链路。
2. **矿洞怪物死亡动画/布娃娃与共享水晶锥发射音效**
   - 修复魔晶研究员、侵蚀骑士及近期矿洞怪物死亡后上半身垂直地面与魔晶异常持续翻滚问题；统一研究员、侵蚀骑士、魔晶构造体水晶锥发射音效并修复召唤白烟材质丢失（同步加固工头黑烟召唤特效 `ForemanSkillVFX`）。
3. **龙门绞车决战大厅首领「绞骸铁魔（`AGantryWinchJuggernautBoss`）」V1–V5**
   - 闭合流形焊合（`156,129→97,725` 顶，开放边 `149,998→175`）、BFS 测地四肢绑骨 + 刚体铁栅/钢甲/背部绞车架锁定 + 去除胸口残留蓝晶 + 熔炉火焰弱点 + 矿工标准攻击距离 + 真物理接地布娃娃倒地 + 喷射 3 颗火山熔岩石块（红圈预警 + 8 s 热油燃烧地面每秒 2 次叠灼烧）与 1.5 s 左手蓄力强化火球（V4 SM6 火山熔岩材质与纯体积火球粒子）。
4. **魔晶方尖碑（`AMagicCrystalObelisk`）`ShatterDeathV11` 碎裂爆炸死亡**
   - 替换旧下沉死亡为 4.65 s 三段式碎裂爆炸：`0–0.62 s` 过载剧震/魔眼蓄能/裂隙能量丝与早期剥落 → `0.62 s` 1:1 剪影切换破损玄武岩底座残骸 `SM_MCO_ShatterPlinthRemnant` + 150 块双面对比 6 桶 ISM 碎片 + `ShockFX` 冲击穹顶 + 5 层 SM6 Niagara `NS_MCO_DeathShatter` + 3 层音效与本地震屏 → `0.62–4.65 s` 确定性 3 次落地弹跳解析物理、冷却暗化与渐隐回收。
5. **全景收尾 12 项 P0 加固、SKILL 沉淀与 SHA-256 归档**
   - 修复绞骸铁魔 `BeginPlay` 晚进重置客户端血量/死尸站立、专用服误载视觉材质/粒子、受击热路径 `LoadObject`、`MaxHealth` 复制（铁魔+构造体）、构造体专服二阶段胸口弱点骨刷、方尖碑晚进异步流送死亡粒子竞态、投射物晚进重播过期爆炸、`ForemanSkillVFX` `IsLocalController()` 相机视角，以及 7 处 Niagara/ISM/光源渲染隔离。
   - UE 5.8 无头 `.uasset` 实测并修复 `SM_GantrySlagBoulder`（3 LOD：`5,120→2,458→1,024`）、`SM_MCO_ShatterPlinthRemnant`（3 LOD：`5,166→2,325→982`）与 `SM_MagicCrystalConstruct_Phase1/2Aura` 剥离无用凸包（`ASSET_FIX_EXIT=0`）。
   - 沉淀 2 处领域 SKILL：[矿洞首领闭合流形测地绑骨与解析碎裂死亡](../../skills/ue5-monster-workflow/references/mine-bosses-geodesic-rig-and-shatter-death.md)（入口 `skills/ue5-monster-workflow/SKILL.md`）与 `skills/ue5-multiplayer-netcode/SKILL.md` 第 37 条。
   - `cleanup-summary.json` 记录本轮同盘移入 `trash/MineBossesCloseout20261213/` 共 **128 份 / 194.70 MB**（`sha256_mismatches=0`，清理 17 个空目录），全量清单位于 `F:/FPSGAMEData/ArtProduction/StorageLayout/MineBossesCloseout20261213/cleanup-manifest.json`。

---

## 本机二进制资产与恢复边界（不随公开源码推送）

- 正式 UE 5.8 包保留于 F 盘 `Content`（`DefaultGame.ini` 既有 `/Game/Monsters/MineZombies` 常驻 Cook 100% 覆盖）：
  - `/Game/Monsters/MineZombies/MagicCrystalConstruct/*`
  - `/Game/Monsters/MineZombies/GantryWinchJuggernaut/*`
  - `/Game/Monsters/MineZombies/MagicCrystalObelisk/ShatterDeathV11/*`（11 新增包）
- 全部可编辑母版、源贴图、源 FBX、导入回执与可复用制作脚本均完整保留于 `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/{MagicCrystalConstruct,GantryWinchJuggernaut,MagicCrystalObelisk/ShatterDeathV11_20261213}/` 与 `Tools/Monsters/{MagicCrystalConstruct,GantryWinchJuggernaut,MagicCrystalObelisk}/`。
- 本机 `FPSGAMEEditor Win64 Development` 已全量编入 `UnrealEditor-FPSGAME.dll`（`2026-12-13 20:03:38`，`OUR_STALE=0/9`，符号实测存在），`runtime_tested=false`，NAS 版本待备份。

## 共享宿主延迟挂点（保留在本机工作区，未夹带未公开并行分支）

为保证公开 `origin/main` 零缺失头文件、零并行会话污染，以下 3 处依赖并行未推送分支（`MineCavern` 地牢事件系统 / `DungeonRandomEventNode` / `DungeonSpawnAudio`）的宿主挂点留在 `D:/FPS3D/FPSGAME` 本机工作区，待对应并行分支公开后随同合入：
- `Source/FPSGAME/Dungeons/MineCavernProgressionSubsystem.{h,cpp}`：「折断的晶牙匕首」复原事件强制刷新 `AMagicCrystalConstructBoss` 隐藏首领挂点（依赖尚未公开的地牢事件推进基座）。
- `Source/FPSGAME/Monsters/MagicCrystalConstructBoss.cpp` 与 `BlueCrystalKnight.cpp` 中的 `DungeonSpawnAudio::BroadcastMonsterSpawn` 调用（依赖尚未公开的 `Dungeons/DungeonSpawnAudio.h`）。
- `Source/FPSGAME/Monsters/BlueCrystalKnight.cpp` 中 `ADungeonRandomEventNode::NotifyTrialReadyForDialogue` / `CompleteTrialDialogueOnAuthority` 试炼事件回写（依赖尚未公开的 `DungeonRandomEventNode` 扩展接口）。
