# 腰带与背包 · Contact27

> [本批清退与恢复](Retirement.md)　阶段宿主和检测图已归档，历史路径用于按清单查找。

> 2026-12-27 收尾版见 [Close27](Close27.md)，包括正式网格最新散列、分级修订、UE 冷回读和本机多人结果。下文保留本次修订前的基线。

[生产索引](../../Docs/Production/README.md) · 同机位图册（已归档） · [原资产清单](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Contact27/Compare/资产清单.csv) · [逐项采样](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Contact27/Compare/穿戴采样.csv) · [上轮记录](Carry.md)

## 2026-12-27 正式接入

修前取 12 月 26 日最后接入的 After。复核[原清单](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Contact27/original151.json)的 151 份源资产及 169 个直接关联包。64 份源资产涉及 75 个替换包，另 87 份源资产的直接关联包沿用。继续展开共用版型、分体包与服装适配件后，本轮合计更新 183 份模型。旧包保留，实际挂接见[正式引用](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Contact27/inventory.json)及[逐字段变更](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Contact27/proposed.json)。

| 部位 | 数量 | 处理 |
| --- | ---: | --- |
| 腰带 | 38 | 按体型和配装调整前带和两侧高度，避开骑士腿甲。弹匣扣件按刚性组处理。6 份箭袋腰带保留袋身刚性区和五箭挂点。 |
| 背带与软包 | 131 | 调整腰封权重、肩顶和侧带，保留重力遮罩与悬挂功能。密陵守卫男女各 5 款避让甲片皮条，女暗影重装 6 款避让弹匣包和胸前饰件。 |
| 分离包体 | 12 | 修整背垫接触面，保留外囊和受力方式，重建并回读四级模型。 |
| 女蓝色法师袍 | 2 | 世界和本地角色模型同步修正髋侧反折，保留蒙皮、材质、布料绑定及遮罩。 |

[回读记录](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Contact27/Compare/packages.json)覆盖 413 个模型层级，未发现退化面、异常法线、无效骨骼或未绑定顶点。原角色本体、动作、物品表、配方和运行时代码不变。最终改动集中在 player_body.json 的 191 个字段及 modular_outfits.json 的 78 个字段。背包适配表更新 [132 条签名](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Contact27/BackpackFit/affected.json)。[原生背包组件](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Contact27/native_contacts.json)覆盖 210 条装配路径，含 14 条回退。重力应用、停稳和分离限制检查均通过。

女袍分层拍摄（已归档）显示隐藏身体和内搭后髋侧仍有暗斑。按裙面与代理的参数对应关系修正。参考姿势下髋裙区域的径向反折候选，三级分别由 109、107、99 个降至 0，物理代理由 18 个降至 0。持枪帧仍有 38、29、9 个朝向候选。布料代理保留 1,920 点、3,712 个三角形及原权重，见[布料回读](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Contact27/Hip02.json)。

## 接触与离身

下表取近景模型，统计投影穿入超过 2 毫米的采样占比。[全量报告](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Contact27/Compare/report.json)另列每个层级、姿势与部位的样本量。投影不反映实际可见穿出面积。

| 部位 | 参考姿势 | 持枪 | 下蹲 |
| --- | ---: | ---: | ---: |
| 腰带整圈 | 0.019% → 0.011% | 0.058% → 0.017% | 0.454% → 0.049% |
| 胸背带 | 0.658% → 0.438% | 1.246% → 0.400% | 3.239% → 0.455% |
| 肩顶 | 1.531% → 0.597% | 1.254% → 0.836% | 5.959% → 2.046% |
| 背垫 | 0.842% → 0.823% | 0.800% → 0.441% | 1.765% → 0.604% |

- 13 套装备、2 个体型、4 款腰带、7 款背包。286 种单件和 728 种同时穿戴组合各取三姿势、四个请求层级，计 3,432 和 8,736 个状态。模型层级不足时取末级。
- 腰带与包体后侧共同覆盖区的 23,682,345 个样本里，2,748 个投影重叠超过 2 毫米，上一版为 3,234 个。3 个超过 1 厘米的候选都来自女荒原盗贼射手的破阵腰带和特勤背包，分层求交保留 2.31、6.54、6.80 毫米间隙，见[射线记录](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Contact27/deep.json)。
- 蹲姿下投影间距超过 3 厘米的样本占比，胸背带为 6.813% → 4.682%，肩顶为 26.998% → 21.609%，腰带为 37.913% → 38.170%，背垫为 26.840% → 27.179%。侧甲、外囊、空腔和悬挂带会影响投影间距。按[肩顶内缘到服装表面采样云的三维距离](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Contact27/crown.json)，三姿势超过 3 厘米的截面分别占 0.000%、0.412%、0.017%。
- 近景下蹲仍有男 ST6 登山包胸背带和部分肩顶组合的超阈值点增加。各项改善、持平和增加数见[分项记录](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Contact27/Compare/breakdown.json)。简易斜挎包保留原悬挂解算。固定姿势下仍可能有局部压入和离身，没有运行 PIE、客户端、联机或连续布料运动。
- 复核时修正了相机射线求交的重心坐标符号。女暗影重装的两处穿出按实际模型沿[相机射线](../../Tools/GarmentLab/Wardrobe20261226/Carry/trace.py)复算，[两点深度](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Carrier27/recheck.json)及同机位复修图（已归档）单列。
- 按记录眼点、目标、视场角和动作帧拍摄。186 个变动单穿搭配有 558 对，26 个代表性组合有 78 对，另有 18 对特写。沿用款可查上轮图组。原图及摘要见[机位表](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Contact27/Compare/cameras.json)。

## 制作与恢复

[制作脚本](../../Tools/GarmentLab/Wardrobe20261226/Carry/)在 D 盘工程。[制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Wardrobe20261226/Carry/Contact27/)、[发布回执](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Contact27/published.json)和[恢复索引](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Contact27/recovery.json)在 F 盘。上轮资产仍须保留 [D 盘联接](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/locations.json)。未生成新的 Y 盘整库快照。

- 包根为 /Game/Characters/BackpackFit20261024/Contact27，正式版本包含 Contact27_WebFinal、Contact27_GuardEdge、Contact27_CarrierEdge、Contact27_PadFinal。腰带为 /Game/Characters/ModularOutfit20260924/BeltAtelier20261216/Contact27/Contact27_Waist02，女袍为 /Game/Characters/ModularOutfit20260924/Wardrobe20261226/Contact27/Hip02。以 [saved_assets.json](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Contact27/saved_assets.json) 为准。
- start27.py 记录输入，skirt27.py、dress_plan.py、web27.py、pads27.py、belt27.py、trim27.py、carrier27.py 制作补丁。私有 GuardStage 工具由 studio.ps1 制作，variants27.ps1 与 batch.ps1 在后台分进程制作和回读。ReleaseFinal 目录保存了原始布料数据、回读及逐包索引。重建应使用散列对应的原包和原顶点顺序，写入独立版本目录。
- routes27.py 汇总候选，revision27.py 叠加密陵守卫细调。release27.py 接入后由 refine27.py 补充女暗影重装 6 个字段。Round1 保存补充前状态，Carrier27 保存这次局部接入记录。按原生 ContactOnly / GravityCheck、scan27.py、details27.py、evidence27.py 顺序复核。图册由 films27.ps1、profile27.py、plates27.ps1、catalog27.py 制作。
- 回退时核对每个字段当前值与 proposed.json 的 new 值及对应包散列，匹配才还原 old。角色表通过 Tools/PlayerBody/config_transaction.py 操作，服装表比较读取字节并按字段合并。背包登记仅恢复匹配的新签名。保留后续修改，勿整表覆盖。
