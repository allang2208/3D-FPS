# Bandit Marksman Set (`BanditMarksmanSet20261209` · 荒原盗贼射手套)

## 1. 功能定位与套装区分（射手系 2/3）
- **套装 ID**：`bandit_marksman`（荒原盗贼射手套，射手系第 2 套，进度 2/3）
- **定位区分**：高机动速射风筝弓手（区别于 `ranger_field` 站桩高暴击爆发 `+10% 暴击 / +25% 暴击伤害 / +5% 防御`）
- **5 件套效果**：移动速度 `+8%`、弓箭拉弓速度 `+15%`（直连 `ColdSteelWeaponStats::BowDrawSpeedBonus`）、弓箭搭箭速度 `+15%`（直连 `ColdSteelBow::NockSpeedMultiplier`）、所有动作体力消耗 `-15%`、奔跑体力消耗 `-15%`、暴击率 `+5%`
- **基础与强化防御**（无 `rarity` 字段，轻盈敏捷皮甲，定位介于法袍与重甲之间）：
  - 5 件合计物防：`base 48` / `perEnhance 17.5`（`+10` 达 `223`）
  - 5 件合计魔防：`magicBase 18` / `magicPerEnhance 7.5`（`+10` 达 `93`）

## 2. 跨盘制作源与正式输出索引
- **外置制作主源（F 盘）**：`F:\FPSGAMEData\ArtProduction\BanditMarksmanSet20261209\`
  - 2K PBR 贴图源文件（基于真 Quixel Megascans 4K 头层棕色牛皮 `xjghdgl` + 蜡麻平织 / 灰白粗麻缠布 / 2/2 斜纹重磅棉麻 / 止滑麂皮 / 三股生皮绳 / 锻打氧化暗铁）：`Textures\T_BM_*_{BC,N,ORM}.png`（9 组共 27 张）
  - 自包含双体型素体与面部点云输入：`Inputs\{jason,kaitlin}_native_body.json`、`Inputs\face_neck_clouds.json.gz`
  - 可编辑 `.blend` 工程：`Mask\Exports\SK_BanditMask_{Jason,Kaitlin}.blend`、`Tunic\Exports\SK_BanditTunic_{Jason,Kaitlin}.blend`、`Gloves\Exports\SK_BanditGloves_Jason.blend`、`Pants\Exports\SK_BanditPants_Jason.blend`、`Boots\Exports\SK_BanditBoots_Jason.blend`
  - 网格与腰带适配中间产物：`Mask\`、`Tunic\`、`FP\`、`Gloves\`、`Pants\`、`Boots\`、`BeltFits\`
  - 覆盖前备份：`Before\`
  - 交付与归档清单：`ue_import_summary.json`、`delivery_receipt.json`、`archive_manifest.json`
- **外置美术评审图（F 盘）**：`F:\FPSGAMEData\ArtReviews\BanditMarksmanSet20261209\`
  - `Sheet0_PBR_BanditMarksman_Swatches.png`
  - `Sheet1_Turnaround_And_Macros.png`
  - `Sheet2_Mask_UntouchedHair_Check.png`
  - `Sheet3_Poses_QuiverBelt_Backpack_1P.png`
  - `Sheet4_Standalone_Pickups_Icons.png`
  - `Sheet5_WaistFix20261209_D3D12.png`（V5 腰部衔接与后仰/蹲姿/全腰带零穿模 16 联 D3D12 实拍验收板；备份与回执位于 `F:\FPSGAMEData\ArtProduction\BanditMarksmanSet20261209\WaistFix20261209\`）
  - `Sheet6_GloveBackFix20261210_D3D12.png`（V6 护弓手套全手背层叠皮革护甲 12 联实态 D3D12 验收板；备份与回执位于 `F:\FPSGAMEData\ArtProduction\BanditMarksmanSet20261209\GloveBackFix20261210\`）
- **项目内脚本（D 盘）**：`D:\FPS3D\FPSGAME\Tools\BanditMarksmanSet20261209\`
- **UE 正式资产（D 盘 / F 盘 `Content` 挂载）**：`/Game/Characters/ModularOutfit20260924/BanditMarksmanSet20261209/`
  - 贴图：`Textures/T_BM_*_{BC,N,ORM}`（27 张 2K 流式贴图，`NeverStream=False`、`TMGS_SHARPEN2`）
  - 材质：`Materials/M_BM_*`（9 套接地写实 PBR 材质，`MSM_DEFAULT_LIT`，SM6 零报错；V4 为 `M_BM_DarkSuede / DarkTwill / WaxedLinen / AshWrap` 接入 SM6 轻量级 Fresnel 绒面微纤掠角光泽）
  - 蒙面巾：`Mask/{Jason,Kaitlin}/SK_BanditMask_{Jason,Kaitlin}`（`follow_body_pose=true`、`covers_scalp_hair=false`、`EHatHairMode::None`，100% 保留男女全部原发型，鼻梁皮条/铁铆钉/颊侧透气铁眼/后颈绳结，V3 收口贴颈下沿严丝插进猎衣立领）
  - 短袖皮猎衣（V3 满肩贴合重制版）：`Tunic/{Jason,Kaitlin}/SK_BanditTunic_{Jason,Kaitlin}_{World,Owner}`（基于 `SK_{Jason,Kaitlin}_Base + SKM_{Jason,Kaitlin}_head_Customizable` 联合皮肤点云构建双层满肩贴合肩轭与贴颈皮立领，彻底封堵 MetaHuman 锁骨/斜方肌露肉与后颈锯齿缝，配 6 枚肩轭锻铁铆钉 + 外三角肌层叠护肩 + 8 铁眼交叉绑带 V 领 + 不对称斜襟与 3 枚水平滚轴铁扣 + 45° 零折角斜挎带含铁扣/工具环/D 环 + 贴腰沙漏褶皱麻布腰封 + 锻铁 O 环皮带/铁端帽垂尾/双生皮绳 + 贴身皮囊与铁件匕首鞘 + 双层铆钉四片开叉皮裙摆 + 纯手臂权重零腋下锯齿卷边短袖；裸露手肘，纯 `pelvis→thigh` 蒙皮，零 Chaos Cloth 与专用服零开销，平整上背）+ 23 套 1P 武器短袖骨骼 `FP/*/SK_*_BanditTunic`
  - 非对称护弓手套（V6 全手背层叠皮革护甲精雕版）：`Gloves/{rig}/SK_BanditGloves_{rig}`（26 套：24 套 1P + Jason + Kaitlin；天鹅绒超细炭褐鹿皮绒手套体 + 按金属甲片 SKILL 全链路重塑的**全手背圆柱极角贴合层叠油蜡皮护甲**（`-84°..+87°` 完整覆盖整个手背及桡/尺两侧掌骨斜面、2 片单调阶梯叠瓦式腕部皮甲无缝探入前臂灰麻缠布下沿、双面实心 `close_back=True` + 暗鹿皮绒内衬 + 缝线包边 + 6 枚锻铁微铆钉 + `sin(π·s)^0.55` 两端收零四指节双明线皮护嵴、等距弧长零拉伸 UV、100% 表皮锁定蒙皮零悬空脱皮）+ 细密亚麻缠布 + 左持弓臂双铁扣油蜡皮护弦臂甲 + 右拉弦臂三圈立体生皮腕绳）
  - 猎行裤（V4 骑行斜纹精修版）：`Pants/{Jason,Kaitlin}/SK_BanditPants{,_boot,_low,_mid,_high}_{Body}`（精纺 2/2 炭灰骑行斜纹呢无缝主裤 + 含 `spine_02` 水密高腰 `Z=105.8/103.5 cm` + 天鹅绒鹿皮绒腰内衬 + 6 枚皮裤袢 + KDTree 贴面平滑大腿内侧鹿皮绒防磨贴片 + 弧形双褶护膝与膝下细皮扣带微铁扣；10 套靴口变体，全衣橱 13 款鞋靴兼容）
  - 翻口猎靴：`Boots/{Jason,Kaitlin}/SK_BanditBoots_{Jason,Kaitlin}`（2 套翻口交叉绑带越野齿底猎靴，全衣橱裤装/法袍自动兼容）
  - 地面拾取：`Pickups/SM_Bandit{Mask,Tunic,Gloves,Pants,Boots}_Pickup`（Non-Nanite、3 LOD、单盒简单碰撞）
  - 图标：`D:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\BanditMarksmanSet20261209\ue_bandit_*.png`（5 张 320×320 透明 RGBA）及 `Icons/T_BM_*_Icon`
  - 外置腰带适配：`/Game/Characters/ModularOutfit20260924/BeltOutfitFit20261206/<ShortName>/<Body>/SK_<ShortName>Belt_<Body>_ue_bandit_tunic`（8 套，含 `ue_leather_quiver_belt` 箭袋腰带，全量 `pen=0.00%`）
