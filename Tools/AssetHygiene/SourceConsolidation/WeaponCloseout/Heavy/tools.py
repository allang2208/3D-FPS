"""Assemble in an empty workspace from the split WPN, original tool and bamboo donor."""
import sys,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from host import *
MESH='Tools/AssetHygiene/SourceConsolidation/Round16/mesh16.py'
sys.path.insert(0,str(actual(MESH).parent))
from mesh16 import mesh
import numpy as np
ART='FData/ArtProduction/SourceAssets/'
ITEM=ART+'Items/'
FISH=ART+'WorldGeneration/FishingSystem/'
R69=ART+'WorldGeneration/FishingCabin/R69_SceneRodHookPolish_20261218/'
PICK=ITEM+'PickaxeMods20261220/'
AXE=ITEM+'AxeMods20261220/'
WPN='SourceAssets/ToolEnhance20260925/'
SOURCE='SourceAssets/BattleAxeReplace20260919/Input/Meshy_AI_Weathered_Battle_Axe_0918025738_texture_fbx/'
def names(d,pattern):
    folder=DATA/d[6:] if d.startswith('FData/')else ROOT/d
    ns=sorted(rel(p)for p in folder.glob(pattern)if p.is_file())
    need(ns,d);return ns
def prepare(g):
    if g=='TL01':
        scripts=['Tools/Production/AxeMods/'+n+'.py'for n in ('author_axe_grips_and_shafts','author_axe_fittings')]
        sources=names(PICK+'Textures/','*.png')+names(SOURCE,'*.png')+[WPN+'Viewmodel/BattleAxe_SingleHand_Split.blend']
        refs_lib=load(actual('SourceAssets/ProductionMasters_20261228/Editions/HammerCollection_20261229.json'))['shared']
        sources+=['SourceAssets/'+r['source']for r in refs_lib.values()]
        refs=names(AXE+'Export/','*.fbx')
    elif g=='TL02':
        scripts=['Tools/Production/PickaxeMods/author_pickaxe_'+n+'_blender.py'for n in ('grips','shafts','fittings')]
        sources=names(PICK+'Textures/','*.png')+names('SourceAssets/RusticPickaxe20260919/Textures/','*.jpg')+[WPN+'Export/RusticPickaxe_World.fbx']
        refs=names(PICK+'Export/','*.fbx')
    elif g=='TL03':
        scripts=['Tools/WorldGeneration/FishingSystem/build_fishing_system_assets_r1.py']
        sources=[R69+'Blender/FishingRod_Bamboo_Pure4KPBR.blend']+names(R69+'Textures4K/FishingRod_Bamboo/','*.png')
        refs=names(FISH+'R1_20261218/FBX/','SK_FC_BambooFishingRod*.fbx')
    else:raise ValueError(g)
    return scripts,sources,refs
def oriented(a):
    # BMesh emits some bridge quads in varying order. Keep every original
    # face's winding and first corner, with attributes aligned by that order.
    raw=a['/PolygonVertexIndex']
    v=np.where(raw<0,-raw-1,raw)
    starts=np.r_[0,np.nonzero(raw<0)[0]+1]
    need(starts[-1]==len(v),'open polygon')
    edges=np.arange(len(v))+1
    edges[starts[1:]-1]=starts[:-1]
    e=a['/Edges']
    E=np.sort(np.column_stack([v[e],v[edges[e]]]),axis=1)
    faces=[tuple(v[s:t])for s,t in zip(starts,starts[1:])]
    idx=sorted(range(len(faces)),key=faces.__getitem__)
    corners=np.concatenate([np.arange(starts[i],starts[i+1]) for i in idx])
    x=dict(a);x['/PolygonVertexIndex']=raw[corners];x['/Edges']=E[np.lexsort(E.T)]
    for k,t in a.items():
        if k.startswith(('/LayerElementMaterial/','/LayerElementSmoothing/')):
            x[k]=t[idx]if len(t)==len(idx)else t
        elif k.startswith(('/LayerElementTangent/','/LayerElementBinormal/')):
            x[k]=t.reshape(-1,3)[corners]
        elif k.startswith('/LayerElementUV/UVIndex'):
            u=k.replace('UVIndex','UV')
            x[u]=a[u].reshape(-1,2)[t[corners]];del x[k]
        elif k=='/LayerElementNormal/NormalsIndex':
            u='/LayerElementNormal/Normals'
            x[u]=a[u].reshape(-1,3)[t[corners]];del x[k]
    return x
def compare(g,d):
    scripts,sources,refs=prepare(g)
    need(len(refs)==(3 if g=='TL03' else 12),g)
    result={}
    for name in refs:
        a,m=mesh(actual(name));b,n=mesh(d/name)
        need(m==n and set(a)==set(b),(name,m,n))
        arrays=len(a)
        if '_fitting_'in name:a,b=oriented(a),oriented(b)
        delta={}
        for k in a:
            need(a[k].shape==b[k].shape,(name,k))
            if not np.array_equal(a[k],b[k]):
                diff=float(np.max(np.abs(a[k].astype('f8')-b[k])))
                delta[k]=diff
                need((('Tangent'in k or 'Binormal'in k)and diff<1e-3)or ('Normals'in k and diff<1e-5),(name,k,diff))
        result[Path(name).stem]=dict(arrays=arrays,delta=delta,slots=m,vertices=len(a['/Vertices'])//3,poly_corners=len(a['/PolygonVertexIndex']))
    if g=='TL03':
        n=FISH+'R1_20261218/fishing_system_r1_manifest.json'
        pair=[load(p)['rod']for p in (actual(n),d/n)]
        for doc in pair:
            del doc['sk_fbx']
            for t in doc['lods']:del t['file']
        need(pair[0]==pair[1],pair)
        dump(d/'rig.json',pair[0])
    dump(d/'verified.json',result)
    print(g,len(result),sum(a['arrays']for a in result.values()),flush=True)
def perform(g,d):
    scripts,sources,_=prepare(g)
    staged={}
    for n in scripts+sources:
        target=n.replace('SourceAssets/ProductionMasters_20261228/Shared/','SourceAssets/')
        staged[target]=copy(d,n,target)
    staged['tool_driver.py']=copy(d,TOOL+'tool_driver.py','tool_driver.py')
    dump(d/'staged.json',staged);dump(d/'scripts.json',scripts)
    blender(d,'tool_driver.py',g)
    need(all(sha(d/n)==h for n,h in staged.items()),'changed input')
    compare(g,d)
if __name__=='__main__':perform(sys.argv[1],new(sys.argv[2]))
