"""Read the packaging CDO and reverse links in a fresh commandlet, without running Cook."""
import json
import os
from pathlib import Path
import sys

root=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(root/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
import unreal
sys.path.insert(0,str(root/'Tools/Build/QA/Audit'))
from world_scope import SKY_KINDS, owners

folder=(root/'Work/QACookScope'/os.environ['FPS_QA_SCOPE_BATCH']).resolve()
folder.relative_to((root/'Work/QACookScope').resolve())
plan=(folder/'dryplan/plan.txt').read_text(encoding='utf-8').splitlines()
db=unreal.AssetRegistryHelpers.get_asset_registry()
db.search_all_assets(True)
db.wait_for_completion()
query=unreal.AssetRegistryDependencyOptions(
    include_soft_package_references=True,include_hard_package_references=True,
    include_searchable_names=True, include_soft_management_references=True,
    include_hard_management_references=True)
pins=set()
maps=set()
choices={}
for row in plan:
    if row.startswith('+'):
        pins.add(row[1:])
    elif row.startswith('@'):
        maps.add(row[1:])
    elif row.startswith('-'):
        length,name=row[1:].split('\t')
        choices[name]=int(length)

live={}
multiple=set()
for asset in db.get_all_assets():
    key=str(asset.package_name)
    if key in live:multiple.add(key)
    live[key]=str(asset.asset_class_path.asset_name)
missing=sorted(pins-live.keys())
preserve={}
accepted=set()
private_edges={}
for name,length in choices.items():
    kind=live.get(name)
    material=(kind=='Material' and name in {
        '/Game/Weapons/HighlandClaymore20260922/GaleWing20261107/Materials/M_GaleWing_Broadblade_Steel',
        '/Game/Weapons/HighlandClaymore20260922/GaleWing20261107/Materials/M_GaleWing_Broadblade_Polish'})
    old_sky=name in SKY_KINDS and SKY_KINDS[name]==kind
    if (not material and not old_sky and kind not in ('SkeletalMesh','StaticMesh','AnimSequence','M14SoftBodyData')) or name in pins or name in multiple:
        preserve[name]='unresolved class, missing asset or required'
        continue
    if (root/'Content'/(name[6:]+'.uasset')).stat().st_size!=length:
        preserve[name]='resized'
        continue
    refs={str(p) for p in (db.get_referencers(unreal.Name(name),query) or [])}
    allowed=owners(name)&accepted
    if refs&allowed: private_edges[name]=sorted(refs&allowed)
    refs-=allowed
    if refs: preserve[name]=sorted(refs)
    else: accepted.add(name)
stats=dict(batch=os.environ['FPSGAME_QUEUE_BATCH'],checks=len(choices),pins=len(pins),missing=missing,
           preserved=preserve,privateEdges=private_edges,eligible=len(choices)-len(preserve),
           eligibleBytes=sum(b for n,b in choices.items() if n not in preserve))
problems=[]
if maps:
    from runtime_maps import catalog
    policy=catalog(root)
    roles=policy['worlds']
    if maps!=set(roles.values()) or not maps.issubset(pins):
        problems.append('Map policy and pins do not match')
    hard=unreal.AssetRegistryDependencyOptions(
        include_hard_package_references=True,include_soft_package_references=False,
        include_searchable_names=False,include_soft_management_references=False,
        include_hard_management_references=False)
    bindings={}
    for name in sorted(maps):
        if live.get(name)!='World':
            problems.append('Unregistered world '+name)
        refs={str(x) for x in db.get_dependencies(unreal.Name(name),query) or []}
        refs.discard(name)
        children={x for x in refs if live.get(x)=='World' and x.startswith('/Game/')}
        hard_refs={str(x) for x in db.get_dependencies(unreal.Name(name),hard) or []}
        bindings[name]=dict(worlds=sorted(children),hardGamePackages=sorted(k for k in hard_refs if k.startswith('/Game/')))
        for child in children-maps:
            problems.append(name+' references undeclared '+child)
        for omitted in refs & accepted:
            problems.append('Would exclude direct map input '+omitted)
    for owner,expected in policy['serialized'].items():
        for target in expected:
            if roles[target] not in bindings[roles[owner]]['worlds']:
                problems.append('Missing serialized world '+target)
    stats['worldBindings']=bindings
try:
    settings=unreal.get_default_object(unreal.load_class(None,'/Script/DeveloperToolSettings.ProjectPackagingSettings'))
    # DeveloperToolSettings is dynamically loaded in this commandlet. Its native
    # reflected field names remain usable even when no Python wrapper was generated.
    def read_field(obj, native, generated):
        try:
            return obj.get_editor_property(native)
        except Exception:
            return obj.get_editor_property(generated)
    for native,prop in (('DirectoriesToAlwaysCook','directories_to_always_cook'),
                        ('DirectoriesToNeverCook','directories_to_never_cook')):
        stats[prop]=[str(read_field(i,'Path','path')) for i in read_field(settings,native,prop)]
    if maps:
        stats['maps_to_cook']=[str(read_field(i,'FilePath','file_path')) for i in read_field(settings,'MapsToCook','maps_to_cook')]
        if sorted(stats['maps_to_cook'])!=sorted(maps):
            problems.append('Resolved MapsToCook differs from the runtime map contract')
        for excluded_root in stats['directories_to_never_cook']:
            if any(path.lower().startswith(excluded_root.lower().rstrip('/')+'/') for path in maps):
                problems.append('World under effective NeverCook root: '+excluded_root)
except Exception as ex:
    stats['configReadError']=str(ex)
    if maps:problems.append(str(ex))
stats['mapErrors']=problems
with (folder/'reverse.json').open('x',encoding='utf-8') as out:
    json.dump(stats,out,ensure_ascii=False,indent=2)
if problems:
    raise RuntimeError('QA map coverage: '+str(problems[:5]))
if missing:
    raise RuntimeError('Missing required packages: '+str(missing[:5]))
