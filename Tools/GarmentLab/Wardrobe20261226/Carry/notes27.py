"""Make a scoped production note from the final assembled reports and image ledger."""
from start27 import *
def note():
    gallery=deliver/'Compare'
    base=read(gallery/'report.json')
    poses=('rest','Rifle.Idle','Crouch.Idle')
    before,after=[base['projection'][v]['0']for v in ('After','Contact27')]
    def change(k,p,metric='under_pct'):
        return f"{before[p][k][metric]:.3f}% → {after[p][k][metric]:.3f}%"
    def row(title,k):
        return '| '+title+' | '+' | '.join(change(k,p)for p in poses)+' |'
    def extra(k):return change(k,'Crouch.Idle','over_pct')
    crown='、'.join('%.3f%%'%base['shoulder_over_3cm_percent'][p][1]for p in poses)
    stats=base['paired']
    verify=read(gallery/'cameras.json')
    assert base['photos']['pairs']==verify['count']==654 and not verify['inspect']
    assert base['originals']==dict(inputs=151,updated_inputs=64,previous_packages=169,updated_packages=75)
    assert base['new']==dict(Belt=38,Harness=131,Cargo=12,Robe=2)and base['levels']==413
    assert stats['states']==8736 and stats['single_states']==3432 and stats['deep']==3 and stats['below_zero']==0
    assert base['component']['tested']==210 and base['component']['changed']==132
    assert all(not v for v in base['read_errors'].values())
    assets=stage.as_posix()
    images=deliver.as_posix()
    text=f"""# 腰带与背包 · Contact27

[生产索引](../../Docs/Production/README.md) · [同机位图册]({images}/Compare/index.html) · [原资产清单]({images}/Compare/资产清单.csv) · [逐项采样]({images}/Compare/穿戴采样.csv) · [上轮记录](Carry.md)

## 2026-12-27 正式接入

修前取 12 月 26 日最后接入的 After。复核[原清单]({assets}/original151.json)的 151 份源资产及 169 个直接关联包。64 份源资产涉及 75 个替换包，另 87 份源资产的直接关联包沿用。继续展开共用版型、分体包与服装适配件后，本轮合计更新 183 份模型。旧包保留，实际挂接见[正式引用]({assets}/inventory.json)及[逐字段变更]({assets}/proposed.json)。

| 部位 | 数量 | 处理 |
| --- | ---: | --- |
| 腰带 | 38 | 按体型和配装调整前带和两侧高度，避开骑士腿甲。弹匣扣件按刚性组处理。6 份箭袋腰带保留袋身刚性区和五箭挂点。 |
| 背带与软包 | 131 | 调整腰封权重、肩顶和侧带，保留重力遮罩与悬挂功能。密陵守卫男女各 5 款避让甲片皮条，女暗影重装 6 款避让弹匣包和胸前饰件。 |
| 分离包体 | 12 | 修整背垫接触面，保留外囊和受力方式，重建并回读四级模型。 |
| 女蓝色法师袍 | 2 | 世界和本地角色模型同步修正髋侧反折，保留蒙皮、材质、布料绑定及遮罩。 |

[回读记录]({images}/Compare/packages.json)覆盖 413 个模型层级，未发现退化面、异常法线、无效骨骼或未绑定顶点。原角色本体、动作、物品表、配方和运行时代码不变。最终改动集中在 player_body.json 的 191 个字段及 modular_outfits.json 的 78 个字段。背包适配表更新 [132 条签名]({assets}/BackpackFit/affected.json)。[原生背包组件]({images}/native_contacts.json)覆盖 210 条装配路径，含 14 条回退。重力应用、停稳和分离限制检查均通过。

[女袍分层拍摄]({images}/Diagnosis/blue_mage_Kaitlin_skirt.png)显示隐藏身体和内搭后髋侧仍有暗斑。按裙面与代理的参数对应关系修正。参考姿势下髋裙区域的径向反折候选，三级分别由 109、107、99 个降至 0，物理代理由 18 个降至 0。持枪帧仍有 38、29、9 个朝向候选。布料代理保留 1,920 点、3,712 个三角形及原权重，见[布料回读]({images}/Hip02.json)。

## 接触与离身

下表取近景模型，统计投影穿入超过 2 毫米的采样占比。[全量报告]({images}/Compare/report.json)另列每个层级、姿势与部位的样本量。投影不反映实际可见穿出面积。

| 部位 | 参考姿势 | 持枪 | 下蹲 |
| --- | ---: | ---: | ---: |
{row('腰带整圈','full')}
{row('胸背带','strap')}
{row('肩顶','saddle')}
{row('背垫','pads')}

- 13 套装备、2 个体型、4 款腰带、7 款背包。286 种单件和 728 种同时穿戴组合各取三姿势、四个请求层级，计 3,432 和 8,736 个状态。模型层级不足时取末级。
- 腰带与包体后侧共同覆盖区的 {stats['samples']:,} 个样本里，{stats['overlap']:,} 个投影重叠超过 2 毫米，上一版为 {stats['previous_over_2mm']:,} 个。3 个超过 1 厘米的候选都来自女荒原盗贼射手的破阵腰带和特勤背包，分层求交保留 2.31、6.54、6.80 毫米间隙，见[射线记录]({images}/deep.json)。
- 蹲姿下投影间距超过 3 厘米的样本占比，胸背带为 {extra('strap')}，肩顶为 {extra('saddle')}，腰带为 {extra('full')}，背垫为 {extra('pads')}。侧甲、外囊、空腔和悬挂带会影响投影间距。按[肩顶内缘到服装表面采样云的三维距离]({images}/crown.json)，三姿势超过 3 厘米的截面分别占 {crown}。
- 近景下蹲仍有男 ST6 登山包胸背带和部分肩顶组合的超阈值点增加。各项改善、持平和增加数见[分项记录]({images}/Compare/breakdown.json)。简易斜挎包保留原悬挂解算。固定姿势下仍可能有局部压入和离身，没有运行 PIE、客户端、联机或连续布料运动。
- 复核时修正了相机射线求交的重心坐标符号。女暗影重装的两处穿出按实际模型沿[相机射线](../../Tools/GarmentLab/Wardrobe20261226/Carry/trace.py)复算，[两点深度]({art.as_posix()}/Carrier27/recheck.json)及[同机位复修图]({images}/Compare/Carrier.jpg)单列。
- 按记录眼点、目标、视场角和动作帧拍摄。186 个变动单穿搭配有 558 对，26 个代表性组合有 78 对，另有 18 对特写。沿用款可查上轮图组。原图及摘要见[机位表]({images}/Compare/cameras.json)。

## 制作与恢复

[制作脚本](../../Tools/GarmentLab/Wardrobe20261226/Carry/)在 D 盘工程。[制作源]({sources.as_posix()}/)、[发布回执]({assets}/published.json)和[恢复索引]({assets}/recovery.json)在 F 盘。上轮资产仍须保留 [D 盘联接]({ac.as_posix()}/locations.json)。未生成新的 Y 盘整库快照。

- 包根为 /Game/Characters/BackpackFit20261024/Contact27，正式版本包含 Contact27_WebFinal、Contact27_GuardEdge、Contact27_CarrierEdge、Contact27_PadFinal。腰带为 /Game/Characters/ModularOutfit20260924/BeltAtelier20261216/Contact27/Contact27_Waist02，女袍为 /Game/Characters/ModularOutfit20260924/Wardrobe20261226/Contact27/Hip02。以 [saved_assets.json]({assets}/saved_assets.json) 为准。
- start27.py 记录输入，skirt27.py、dress_plan.py、web27.py、pads27.py、belt27.py、trim27.py、carrier27.py 制作补丁。私有 GuardStage 工具由 studio.ps1 制作，variants27.ps1 与 batch.ps1 在后台分进程制作和回读。ReleaseFinal 目录保存了原始布料数据、回读及逐包索引。重建应使用散列对应的原包和原顶点顺序，写入独立版本目录。
- routes27.py 汇总候选，revision27.py 叠加密陵守卫细调。release27.py 接入后由 refine27.py 补充女暗影重装 6 个字段。Round1 保存补充前状态，Carrier27 保存这次局部接入记录。按原生 ContactOnly / GravityCheck、scan27.py、details27.py、evidence27.py 顺序复核。图册由 films27.ps1、profile27.py、plates27.ps1、catalog27.py 制作。
- 回退时核对每个字段当前值与 proposed.json 的 new 值及对应包散列，匹配才还原 old。角色表通过 Tools/PlayerBody/config_transaction.py 操作，服装表比较读取字节并按字段合并。背包登记仅恢复匹配的新签名。保留后续修改，勿整表覆盖。
"""
    path=P/'SourceAssets/Wardrobe20261226/Contact27.md'
    if path.exists() and path.read_text(encoding='utf-8-sig')!=text:raise RuntimeError('protect existing note')
    path.write_text(text,encoding='utf-8')
    print('CARRY_NOTE',path)
if __name__=='__main__':note()
