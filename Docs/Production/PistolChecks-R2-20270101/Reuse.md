# 手枪的跨枪复用关系

[返回总览](README.md) · [目录和持握分支](fixture.json) · [装入与卸下原始记录](LoadoutsR2.json) · [逐条结论](Cases.md)

本轮检查 123 条待核手枪改造。此前已结的 17 条不重新取样。同一个改造编号可以在多把枪上出现，实际网格须按宿主和枪身分开取。以下只统计本批枪身子组件中读到的静态网格。独立装填器、内嵌纹理、枪身替换和动作供体另行记录。

## 实际由多款手枪共同使用的挂件网格

- M1911、G18　`/Game/Weapons/CommonHK41620260930/Meshes/SM_Pistol_multi_caliber_suppressor`
- M1911、Pit Viper 2011、G18、.50 Desert Eagle、Dan-Wesson 715、RSH-12　`/Game/Weapons/G18/Pulse18_20261229/MarkerLauncher/SM_P18_MarkerLauncher`

## 共享改造编号

其他枪型一栏只记录目录中出现相同选项的项目，用来保留跨枪依赖。没有改动或代为核销这些枪的专属内容。

|选项|本轮手枪宿主|手枪实际挂件网格种数|目录中的其他枪型|
|---|---|---:|---|
| `blessed_laser` | M1911、Pit Viper 2011、G18、.50 Desert Eagle、Dan-Wesson 715、RSH-12 | 6 | 725、m24 |
| `brake` | M1911、Pit Viper 2011、G18、.50 Desert Eagle | 4 | a762、akm、ash12、hk416、lmg201、m16a2、m24、m249、m4a1、pkm_lowpoly、qbz191、svch、svd |
| `ext_mag` | M1911、Pit Viper 2011、G18、.50 Desert Eagle | 5 | a762、akm、ash12、hk416、m16a2、m4a1、qbz191、svch、svd |
| `flashlight` | M1911、Pit Viper 2011、G18、.50 Desert Eagle、Dan-Wesson 715、RSH-12 | 6 | 725、a762、akm、ash12、hk416、lmg201、m16a2、m24、m249、m4a1、m870、pkm_lowpoly、qbz191、saiga12k、super90、svch、svd |
| `holographic` | M1911、Pit Viper 2011、G18、.50 Desert Eagle、Dan-Wesson 715 | 5 | 725、a762、akm、ash12、hk416、lmg201、m16a2、m24、m249、m4a1、m870、pkm_lowpoly、qbz191、saiga12k、super90、svch、svd |
| `kv_scope_4x` | RSH-12 | 2 | 725、a762、akm、ash12、hk416、lmg201、m16a2、m24、m249、m4a1、m870、pkm_lowpoly、qbz191、saiga12k、super90、svch、svd |
| `laser` | M1911、Pit Viper 2011、G18、.50 Desert Eagle、Dan-Wesson 715、RSH-12 | 6 | 725、a762、akm、ash12、hk416、lmg201、m16a2、m24、m249、m4a1、m870、pkm_lowpoly、qbz191、saiga12k、super90、svch、svd |
| `legendary_full_auto_trigger` | M1911、Pit Viper 2011、.50 Desert Eagle | 未单列 | 无 |
| `multi_caliber_suppressor` | M1911、Pit Viper 2011、G18、.50 Desert Eagle、Dan-Wesson 715 | 4 | a762、akm、ash12、hk416、lmg201、m16a2、m249、m4a1、pkm_lowpoly、qbz191、svch、svd |
| `panoramic_red_dot` | M1911、Pit Viper 2011、G18、.50 Desert Eagle、Dan-Wesson 715、RSH-12 | 7 | 725、a762、akm、ash12、hk416、lmg201、m16a2、m24、m249、m4a1、m870、pkm_lowpoly、qbz191、saiga12k、super90、svch、svd |
| `pistol_grip_diamond` | M1911、Pit Viper 2011、G18、.50 Desert Eagle、RSH-12 | 6 | 无 |
| `pistol_grip_granular` | M1911、Pit Viper 2011、G18、.50 Desert Eagle、RSH-12 | 6 | 无 |
| `pistol_grip_quickdot` | M1911、Pit Viper 2011、G18、.50 Desert Eagle、RSH-12 | 6 | 无 |
| `prism_scope_2x` | RSH-12 | 2 | 725、a762、akm、ash12、hk416、lmg201、m16a2、m24、m249、m4a1、m870、pkm_lowpoly、qbz191、saiga12k、super90、svch、svd |
| `pso1_4x` | RSH-12 | 2 | a762、akm、pkm_lowpoly |
| `smart_marker_launcher` | M1911、Pit Viper 2011、G18、.50 Desert Eagle、Dan-Wesson 715、RSH-12 | 1 | 无 |
| `tactical_suppressor` | M1911、Pit Viper 2011、G18、.50 Desert Eagle | 4 | a762、akm、ash12、hk416、lmg201、m16a2、m24、m249、m4a1、pkm_lowpoly、qbz191、svch、svd |
| `titanium_brake` | M1911、Pit Viper 2011、G18、.50 Desert Eagle | 4 | a762、akm、ash12、hk416、lmg201、m16a2、m24、m249、m4a1、pkm_lowpoly、qbz191、svch、svd |
| `true` | M1911、Pit Viper 2011、G18、.50 Desert Eagle | 4 | a762、akm、ash12、hk416、lmg201、m16a2、m24、m249、m4a1、pkm_lowpoly、qbz191、svch、svd |
| `vex_30m_heavy` | M1911、Pit Viper 2011、G18、.50 Desert Eagle | 4 | a762、akm、ash12、hk416、lmg201、m16a2、m24、m249、m4a1、pkm_lowpoly、qbz191、svch、svd |

## 装备分支与共用动作

下表来自各分支的网格入口。各型号按双持两侧、主手、搭配时的副手和独立分支分别核对。共用第三人称上身动作见 [动作组资源](Interfaces.json)，姿态超限详见[诊断](Diagnostics.md)。

|型号|双持右|双持左|主手|副手|独立分支|
|---|---|---|---|---|---|
| M1911 | `SK_Dual_N9_r` | `SK_Dual_N9_l` | `SK_N9_Manny` | `SK_Dual_N9_l` | `SK_N9_Manny` |
| Pit Viper 2011 | `SK_Dual_PitViper2011_r` | `SK_Dual_PitViper2011_l` | `SK_PitViper2011_Manny` | `SK_Dual_PitViper2011_l` | `SK_PitViper2011_Manny` |
| G18 | `SK_Dual_G18_r` | `SK_Dual_G18_l` | `SK_G18_Manny` | `SK_Dual_G18_l` | `SK_G18_Manny` |
| .50 Desert Eagle | `SK_Dual_DE50_r` | `SK_Dual_DE50_l` | `SK_DE50_Manny` | `SK_Dual_DE50_l` | `SK_Dual_DE50_l` |
| Dan-Wesson 715 | `SK_Dual_DW715_r` | `SK_Dual_DW715_l` | `SK_DW715_Manny` | `SK_Dual_DW715_l` | `SK_DW715_Manny` |
| RSH-12 | `SK_Dual_RSH12_r` | `SK_Dual_RSH12_l` | `SK_RSH12_Manny` | `SK_Dual_RSH12_l` | `SK_RSH12_Manny` |

RSH-12 重型消音器和战术方镜分别按实际组件的 `SM_RSH12_CubeSuppressor_Long` 和 `SM_EOTH_RSH12` 取证。沙鹰 Ferro 的握把走内嵌纹理分支。这些例外不用于更改其他枪型的假设。
