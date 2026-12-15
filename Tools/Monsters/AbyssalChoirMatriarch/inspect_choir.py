"""Read production projectile slots and corpse binding settings for the Choir revision."""
import os,unreal as u,json
from pathlib import Path
base='/Game/Monsters/MineZombies/'
def path(a):return a.get_path_name() if a else None
def slots(a,kind):
    return [dict(slot=str(s.get_editor_property('material_slot_name')),material=path(s.get_editor_property('material_interface'))) for s in a.get_editor_property(kind)]
p=u.load_asset(base+'BlueCrystalOreSpider/Props/SM_BlueCrystalSpider_Shard')
b=u.load_asset(base+'AbyssalChoirMatriarch/Meshes/SK_AbyssalChoirMatriarch')
mi=u.load_asset(base+'BlueCrystalOreSpider/Materials/MI_BlueCrystalSpider_CrystalShard')
d=u.load_asset(base+'AbyssalChoirMatriarch/Corpse/DA_Choir_SoftCorpse')
out=dict(shard=slots(p,'static_materials'),body=slots(b,'materials'),parent=path(mi.get_editor_property('parent')),mat=path(mi),
    collapse=d.get_editor_property('collapse_in_place'),unsupported=len(d.get_editor_property('unsupported_nodes')),
    dimensions=str(p.get_bounding_box()))
(Path(os.environ['CHOIR_BATCH'])/'input.json').write_text(json.dumps(out,indent=2),encoding='utf8')
print('CHOIR_INPUT',out,flush=True)
