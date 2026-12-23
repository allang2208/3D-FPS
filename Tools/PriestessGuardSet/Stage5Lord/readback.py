"""Read the real saved package set with UE's Python commandlet, never save a package."""
import json,os
from pathlib import Path
import unreal as u

root = '/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222'
dest = Path(os.environ['PG_REPORT'])
source = Path(os.environ['PG_RECEIPT'])
report = dict(source=u.Paths.project_dir(), assets={}, issues=[])
live = json.loads(source.read_text(encoding='utf8'))['published']
names = [v['path'][:-7] for v in live]
if os.environ.get('PG_R9') == '1':
    names.append('Guard/Weapon/SM_PG_Halberd')
if os.environ.get('PG_R9') == '2':
    armor=json.loads((source.parents[1]/'Stage2R9/import.json').read_text(encoding='utf8'))
    names=[a['asset'].split('.')[0].removeprefix(root+'/') for group in ('skeletal','static') for a in armor[group].values()]
sm = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
sk = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
def opt(obj, prop, default=None):
    try:
        return obj.get_editor_property(prop)
    except Exception:
        return default
def path(asset):
    return asset.get_path_name() if asset else None
for name in names:
    key = root + '/' + name
    item = u.EditorAssetLibrary.load_asset(key)
    if not item:
        report['issues'].append('missing ' + key)
        continue
    d = report['assets'][name] = dict(kind=item.get_class().get_name())
    try:
        if isinstance(item,u.Texture2D):
            d.update(size=[item.blueprint_get_size_x(),item.blueprint_get_size_y()],srgb=opt(item,'srgb'),
                max_size=opt(item,'max_texture_size'),compression=str(opt(item,'compression_settings')),
                stream=not opt(item,'never_stream'),mips=str(opt(item,'mip_gen_settings')),bias=opt(item,'lod_bias'))
        elif isinstance(item,u.Material):
            d.update(blend=str(opt(item,'blend_mode')),skeletal=opt(item,'used_with_skeletal_mesh'),
                cloth=opt(item,'used_with_clothing'),nanite=opt(item,'used_with_nanite'),two_sided=opt(item,'two_sided'))
        elif isinstance(item,u.AnimSequence):
            d.update(root_motion=opt(item,'enable_root_motion'),length=item.get_play_length(),skeleton=path(opt(item,'skeleton')))
        elif isinstance(item,u.SkeletalMesh):
            d.update(nanite=opt(opt(item,'nanite_settings'),'enabled'),lods=sk.get_lod_count(item),
                skeleton=path(opt(item,'skeleton')),physics=path(opt(item,'physics_asset')),
                materials=[path(opt(m,'material_interface')) for m in opt(item,'materials',[])])
        elif isinstance(item,u.StaticMesh):
            d.update(nanite=opt(opt(item,'nanite_settings'),'enabled'),lods=sm.get_lod_count(item),
                screen=list(sm.get_lod_screen_sizes(item)),simple=sm.get_simple_collision_count(item),
                convex=sm.get_convex_collision_count(item),materials=[path(opt(m,'material_interface')) for m in opt(item,'static_materials',[])])
    except Exception as exc:
        report['issues'].append(name+' '+repr(exc))
dest.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
print('PG_REPORT',str(dest),len(report['assets']),report['issues'],flush=True)
