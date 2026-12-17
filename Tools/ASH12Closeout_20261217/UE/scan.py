"""Read the mounted game packages under an isolated UE project. No saves."""
from pathlib import Path
import json,os,unreal as u
out=Path(os.environ['ASH_CLOSE'])
home=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))/'Weapons/ASH12'
if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():raise RuntimeError('Commandlet required')
def soft(p):return '/Game/Weapons/ASH12/'+p.relative_to(home).with_suffix('').as_posix()
targets=[p for folder in ('EclipseX_R3','RoseLine_R3','RoseLineFX_20261216','Signature_20261217','CheekRest20260919') for p in (home/folder).rglob('*.uasset')]
targets+=[home/'Surface20260919/SK_ASH12_Surface.uasset']
ref=u.load_asset(soft(targets[-1]))
meshes={};tex={};failed=[];types={}
for p in sorted(targets):
    name=soft(p)
    obj=u.load_asset(name)
    if not obj:failed.append(name);continue
    types[name]=obj.get_class().get_name()
    if isinstance(obj,(u.SkeletalMesh,u.StaticMesh)):
        u.AutomationLibrary.finish_loading_before_screenshot()
        base,levels,mats=u.AshInventory.inspect(obj,ref).split('|')
        m=dict(zip(('nanite','collision_shapes','bones','bone_diffs','morphs'),map(int,base.split(','))))
        m['lods']=[dict(zip(('triangles','vertices','sections','screen','uv'),(int(t),int(v),int(s),float(q),int(uv)))) for t,v,s,q,uv in (line.split(',') for line in levels.strip(';').split(';'))]
        m['slots']=mats.strip(';').split(';')
        meshes[name]=m
    elif isinstance(obj,u.Texture2D):
        tex[name]=dict(width=obj.blueprint_get_size_x(),height=obj.blueprint_get_size_y(),srgb=obj.get_editor_property('srgb'),neverStream=obj.get_editor_property('never_stream'),compression=str(obj.get_editor_property('compression_settings')),lod_bias=obj.get_editor_property('lod_bias'),maximum=obj.get_editor_property('max_texture_size'))
(out/'assets.json').write_text(json.dumps(dict(meshes=meshes,textures=tex,failed=failed,types=types),indent=2))
u.log('ASH_INVENTORY '+str([len(meshes),len(tex),len(failed)]))
