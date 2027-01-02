"""Blender production worker: local input set only. No image rendering or UE."""
import bpy
import sys
from pathlib import Path
import hashlib
import os
import json
import numpy as np

root = Path.cwd().resolve()
if root.parent.parent.name != 'CookDish-01a2cd38' or Path(__file__).resolve().parent != root:
    raise RuntimeError("Use rebuild.py in an empty production directory")
blender = Path(bpy.app.binary_path).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(root))
seen = set()
def guard(evt, args):
    if evt in ('subprocess.Popen','socket.connect','os.system'):
        raise PermissionError(evt)
    if evt == 'open' and not isinstance(args[0], int):
        p = Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(root):
            seen.add(p.relative_to(root).as_posix())
        elif not p.is_relative_to(blender):
            raise PermissionError(str(p))

sys.addaudithook(guard)
import author_aaa_seasonings_and_dish as a
import author_egg_and_tomato_eggs as egg
import author_heightmap_dishes as hm
import author_claypot_and_soup as soup

def triad(folder, stem):
    return tuple(folder/(stem+'_'+k+'.png') for k in ('BC','N','ORM'))

def maps(folder, label):
    return {k.lower():folder/('T_Dish_'+label+'_'+k+'.png') for k in ('BC','N','ORM','HMask')}

food = triad(a.TEX_DIR,'T_Cook_FoodDish')
seasons = triad(a.TEX_DIR,'T_Cook_Seasonings')
eggs = triad(a.TEX_DIR,'T_Cook_EggAndDish')
clay = triad(soup.TEX_DIR,'T_Cook_ClayPot')
tomato_egg = maps(hm.TEX_DIR,'TomatoEggs')
tomato_pork = maps(hm.TEX_DIR,'TomatoPork')
veg_soup = maps(soup.TEX_DIR,'VegMeatSoup')
aaa = lambda: a.build_cycles_pbr_materials(seasons,food)
cup = lambda: soup.build_cycles_claypot_materials(clay,veg_soup)
stir = lambda: hm.build_cycles_culinary_materials(tomato_egg,tomato_pork)
group = sys.argv[-1]

if group=='FOOD':
    import author_flour_sack as flour
    flour_tex = triad(flour.TEX_DIR,'T_Cook_FlourSack')
    specs = [
        ('SM_Seasoning_Salt',a.build_seasoning_salt,aaa),
        ('SM_Seasoning_Sugar',a.build_seasoning_sugar,aaa),
        ('SM_Seasoning_Oil',a.build_seasoning_oil,aaa),
        ('SM_Seasoning_Vinegar',a.build_seasoning_vinegar,aaa),
        ('SM_CookingPiece_Meat',a.build_cooking_piece_meat,aaa),
        ('SM_Ingredient_Egg',egg.build_ingredient_egg,lambda: egg.build_cycles_egg_and_food_materials(eggs,food)),
        ('SM_CookingPiece_Egg',hm.build_upgraded_wok_egg_piece,stir),
        ('SM_CookingPiece_Tomato',hm.build_upgraded_wok_tomato_piece,stir),
        ('SM_CookingPiece_Veggie',soup.build_upgraded_stew_veggie_piece,cup),
        ('SM_Ingredient_Flour',flour.build_flour_sack,lambda: flour.build_cycles_flour_material(*flour_tex,flour.TEX_DIR/'T_Cook_FlourWeaveDetail_N.png')),
    ]
elif group=='DISH':
    import author_crystal_dumplings as dumpling
    dumpling_tex = triad(dumpling.TEX_DIR,'T_Cook_CrystalDumpling')
    crystal = lambda: dumpling.build_cycles_materials(*dumpling_tex)
    h_eggs=np.load(hm.TEX_DIR/'tomato_eggs_height_cm.npy', allow_pickle=False)
    h_pork=np.load(hm.TEX_DIR/'tomato_pork_height_cm.npy', allow_pickle=False)
    h_soup=np.load(soup.TEX_DIR/'veg_meat_soup_height_cm.npy', allow_pickle=False)
    specs = [
        ('SM_CookingPlate',a.build_cooking_plate,aaa),
        ('SM_Dish_TomatoScrambledEggs',lambda i:hm.build_heightmap_tomato_scrambled_eggs(i,h_eggs),stir),
        ('SM_Dish_TomatoStirFryPork',lambda i:hm.build_heightmap_tomato_stir_fry_pork(i,h_pork),stir),
        ('SM_Dish_VegetableMeatSoup',lambda i:soup.build_heightmap_vegetable_meat_soup(i,h_soup),cup),
        ('SM_Dish_CrystalDumplings',dumpling.build_plated_crystal_dumplings,crystal),
        ('SM_CookingPiece_Dumpling',dumpling.build_single_cooking_dumpling_piece,crystal),
    ]
else:
    raise RuntimeError(group)
results = {}
image_sources = set()
for name, make, materials in specs:
    for i in (0,1,2):
        a.clear_scene()
        mats=materials()
        hc=make(i)
        obj=hc.finish(mats,seat_z0=True)
        mesh=obj.data
        if i==0 and name.startswith('SM_Seasoning_'):
            # The original LOD0 export followed icon production. Blender derives
            # the FBX material AmbientColor from the presence of that World.
            # Restore the world, without rendering icons or changing geometry.
            world=bpy.data.worlds.new("IconWorld")
            bpy.context.scene.world=world
            world.use_nodes=True
        if bpy.data.libraries or not mesh.uv_layers:
            raise ValueError('External library or missing UVs '+name)
        for img in bpy.data.images:
            if img.source!='FILE':
                continue
            p=Path(bpy.path.abspath(img.filepath)).resolve()
            if not p.is_relative_to(root) or not p.is_file():
                raise ValueError(str(p))
            image_sources.add(p.relative_to(root).as_posix())
        f=name+'_LOD'+str(i)+'.fbx'
        dst=root/'output'/f
        if dst.exists():
            raise FileExistsError(dst)
        a.export_fbx(obj,dst)
        xyz=np.array([v.co for v in mesh.vertices])*100
        out=dict(slotNames=[s.name for s in mesh.materials],triangles=sum(len(face.vertices)-2 for face in mesh.polygons),
                 vertices=len(mesh.vertices),uvs=[l.name for l in mesh.uv_layers],min_cm=xyz.min(axis=0).tolist(),
                 max_cm=xyz.max(axis=0).tolist(),sha256=hashlib.sha256(dst.read_bytes()).hexdigest())
        results[f]=out
        print(f,out['triangles'],flush=True)

with (root/'trace.json').open('x',encoding='utf8')as f:
    json.dump(dict(group=group,blender=bpy.app.version_string,paths=sorted(seen),images=sorted(image_sources),
                   files=results),f,ensure_ascii=False,indent=2)
