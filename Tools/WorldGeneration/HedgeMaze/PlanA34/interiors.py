from pathlib import Path
import unreal as u
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))

# Read the installed versions, including the overrides inherited by the tavern.
paths={
    "TavernFrame":"/Game/WorldGeneration/VillageTavern/PolishV2/Materials/MI_TavernV2_DarkJoinery",
    "TavernFurniture":"/Game/WorldGeneration/VillageTavern/PolishV2/Materials/MI_TavernV2_WeatheredOak",
    "ShopCabinet":"/Game/WorldGeneration/TemperateHills/VillageMagicShop/Materials/MI_MagicShop_CabinetWalnut",
    "ShopPanel":"/Game/WorldGeneration/TemperateHills/VillageMagicShop/Materials/MI_MagicShop_AgedCabinetOak",
    "ShopBooks":"/Game/WorldGeneration/TemperateHills/VillageMagicShop/Materials/MI_MagicShop_AgedParchment"
}
result={}
for k,path in paths.items():
    m=must(path)
    d=dict(path=path,parent=m.get_base_material().get_path_name())
    d['params']={s:round(ed.get_material_instance_scalar_parameter_value(m,s),4) for s in ('CreviceDark','Desaturate','EdgeWear','FloorScuff','RoughMul','RoughBias')}
    tint=ed.get_material_instance_vector_parameter_value(m,'StyleTint')
    d['tint']=[round(x,4) for x in (tint.r,tint.g,tint.b)]
    d['maps']={str(n):t.get_path_name() for n in ed.get_texture_parameter_names(m) if (t:=ed.get_material_instance_texture_parameter_value(m,n))}
    result[k]=d
    print('HM34',k,d['tint'],d['params'])
receipt('interior',result)
