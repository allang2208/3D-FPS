"""Finish R9 imports and commit the generator external actor inside the isolated host."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from batch import *
import unreal as u
import recipe
import import_kit
# Capture and both Blender stages must be closed before this commandlet starts.
for key in read(BATCH/'input_meshes.json'):
    row=import_kit.components[key]
    if isinstance(row,dict) and key not in import_kit.journal:raise RuntimeError('Waiting for tangent exchange: '+key)
here(u)
world=u.EditorLoadingAndSavingUtils.load_map('/Game/'+MAP)
gen,=u.GameplayStatics.get_all_actors_of_class(world,u.AuthoredDungeonGenerator)
live=read(BATCH/'live.json')
layer=recipe.build_layer(live)
out=recipe.apply(live,layer)
gen.modify()
gen.set_editor_property('module_catalog_json',json.dumps(out,ensure_ascii=False,separators=(',',':')))
dirty=list(u.EditorLoadingAndSavingUtils.get_dirty_map_packages())+list(u.EditorLoadingAndSavingUtils.get_dirty_content_packages())
prefix='/Game/__ExternalActors__/'+MAP+'/'
owned=[p for p in dirty if p.get_name().lower().startswith(prefix.lower()) or p.get_name()=='/Game/'+MAP]
if not owned or not u.EditorLoadingAndSavingUtils.save_packages(owned,False):raise RuntimeError('Generator not saved')
write(BATCH/'map-after.json',out)
write(BATCH/'module_layer.json',layer)
write(BATCH/'catalog.json',recipe.apply(read(BATCH/'Before/SourceAssets/DungeonFacilityFlow20261007/Config/catalog.json'),layer))
write(BATCH/'world.json',dict(map=MAP,revision=REV,packages=[p.get_name() for p in owned],
    modules=len(out['modules']),kit=len(import_kit.kit),component_count=len(layer['components']),
    transfers=len(layer['transfers']),meshes=len(import_kit.journal),runtime_tested=False))
print('Blackout R9 saved',len(owned),'packages')
