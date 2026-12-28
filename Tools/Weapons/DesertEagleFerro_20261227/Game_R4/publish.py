"""Finalize the freshly imported grip packages in a new background process."""
from pathlib import Path
import os,json,unreal as u
folder=Path(os.getenv('FPS_ART_DATA','F:/FPSGAMEData'))/'ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R4'
receipt=json.loads((folder/'grip-assets.json').read_text(encoding='utf8'))
root='/Game/Weapons/DesertEagle/FerroMKIV_20261228/'
paths=[]
for k,v in receipt.items():
    if k.startswith('icon'):paths.append(v);continue
    for key in ['BC','ORM','N_DX']:paths.append(root+'Textures/T_DE50_'+k+'_'+key)
    paths.append(v['material'])
    if 'path' in v:paths.append(v['path'])
saved=[]
for path in paths:
    ob=u.load_asset(path)
    if not ob:raise RuntimeError(path)
    u.EditorAssetLibrary.set_metadata_tag(ob,'DE50GripEdition','Game_R4')
    if not u.EditorAssetLibrary.save_loaded_asset(ob,False):raise RuntimeError('Could not save '+path)
    saved.append(ob.get_path_name())
(folder/'published-grip.json').write_text(json.dumps(saved,indent=2),encoding='utf8')
u.log('FERRO_R4_SAVED '+str(len(saved)))
