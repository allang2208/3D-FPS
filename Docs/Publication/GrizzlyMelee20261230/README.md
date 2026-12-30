# 灰熊与持续近战收尾 · 2026-12-30

## 现用入口

- [动作制作](../../../SourceAssets/Wildlife/GrizzlyBear/README.md)和[制作脚本](../../../Tools/Wildlife/GrizzlyBear/)对应外置源 `F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/`。R1 保留原作、许可和初始绑定，R2 网格、待机与步行配合 R3 奔跑，R4 保留原片与拟合数据，R5 为受击、倒地和恢复精修版。攻击使用 R6/Pounce 的 LandingLock 和 R6/Claws 的 ClawDrive。两个爪击旧目录内的 GLB、绑定和参数是两次精修的输入。
- 游戏使用 `/Game/Monsters/Wildlife/GrizzlyBear` 下 R2、R3、R5、R6、R7 和 R12。R7 活体和软体死亡网格沿用 R12 材质。固定林区选点见 [R11](../../../SourceAssets/Wildlife/GrizzlyBear/R11.md)，后肢支撑见 [R13](../../../SourceAssets/Wildlife/GrizzlyBear/R13.md)，保底掉落与横扫追扑见 [R14](../../../SourceAssets/Wildlife/GrizzlyBear/R14.md)。[物种配置](../../../Content/ColdSteelData/wildlife.json) 的 `grizzly_bear` 使用 `weighted_one`。
- [逐怪分流](../../Monsters/monster-advance-roster-20261229.md)、[实际接触记录](../../Monsters/monster-melee-live-20261229.md)、[联机与网格记录](../../Monsters/grizzly-melee-closeout-20261230.md)、[怪物工作流](../../../skills/ue5-monster-workflow/SKILL.md)及[联机收尾](../../../skills/fpsgame-task-closeout-audit/references/monster-network-closeout.md)按这次交付版本使用。

## 源码边界

发布基于 `d4ddca5cc95eeb092e980fec7d37505512bdc1b8`。为保护共享索引，使用本工程下的独立 Git 工作树元数据，未复制完整工程。针对共享文件只移入本次改动，保留远端原有怪物平衡与技能分支。手脑怪的范围起手沿用该基线的目标坐标，共生之心沿用该基线的移动组件。

远端基线缺少以下三个文件，其余任务的未发布整类实现不在本次发布范围内。完整开发树已含这三处改动，不能重复套用。后续合入相应基础源码时先核对补丁是否已包含，再按原路径执行 `git apply --check`，确认上下文后再合并。

| 基础文件 | 此次接入 |
| --- | --- |
| [MonsterPreloadRegistry.cpp](MonsterPreloadRegistry.cpp.patch) | 灰熊按类、名称和主体网格预载 |
| [MimicSpriteBoss.cpp](MimicSpriteBoss.cpp.patch) | 拟态魔晶双刃分段跟步 |
| [MonsterSpacingAuditCommandlet.cpp](MonsterSpacingAuditCommandlet.cpp.patch) | 近战垫步、命中与网格采集入口，依赖原间距检查与相机保护检查实现 |

本次只发布项目源码、工具、文本配置和制作记录。原始模型、七段视频、声音、权重、第三方运行环境、UE 资产和模块留在本机。历史构建与联机记录针对本机完整开发树，未对这一远端组合构建、打包或开局。

## 同盘清退与恢复

本批标识 `GrizzlyMelee_20261230_1207`。清单在 [F 盘制作源的 Closeout_20261230](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/Closeout_20261230/)。按 `verified.jsonl` 的 id 打开相应 JSON，可查原路径、目标路径、替代物、大小和 SHA-256。原有 R4 帧缓存另见 `MCA-R4-previous.json`。清单与隔离区分开存放。

评审 GIF、截图、推理预览、旧制品、临时角色与改前副本已移到 `D:/FPS3D/FPSGAME/trash/` 和 `F:/FPSGAMEData/trash/` 下的本批目录。旧记录中的路径描述制作时状态。若需取回，先比对清单散列，原路径空闲时再还原，不能覆盖之后的修改。手动清空后清单仅作追溯，不能恢复被清空的文件。未向 NAS 写入备份。
