"""Headless Blender only. No import into UE. Geometry comparisons run separately."""
import bpy,sys,json,ast,hashlib,os
from pathlib import Path
import numpy as np
mode=sys.argv[sys.argv.index('--')+1]
root=Path.cwd()
weapons=root/'FData/ArtProduction/SourceAssets/Weapons'
def arrays(file):
    from io_scene_fbx.parse_fbx import parse
    result={}
    def walk(n,k):
        if n.props and isinstance(n.props[0],__import__('array').array):
            result[k]=(n.id.decode(),np.asarray(n.props[0]))
        for i,child in enumerate(n.elems):
            walk(child,k+'/'+child.id.decode()+str(i))
    obj=next(t for t in parse(str(file))[0].elems if t.id==b'Objects')
    for i,geo in enumerate(t for t in obj.elems if t.id==b'Geometry'):
        walk(geo,'geometry'+str(i))
    for key in ('Vertices','PolygonVertexIndex','UV','Normals','Materials'):
        if not any('/'+key in item for item in result):raise ValueError((file,key))
    # BMesh can permute polygons. Canonicalize by winding-preserving cyclic rotation
    # followed by a face permutation, applying the same map to every corner stream.
    raw=next(a for name,a in result.values() if name=='PolygonVertexIndex')
    if not np.array_equal(np.flatnonzero(raw<0),np.arange(2,len(raw),3)):raise ValueError('Non-triangular export')
    v=np.where(raw<0,-1-raw,raw).reshape(-1,3)
    cyclic=(np.arange(3)+v.argmin(1)[:,None])%3
    faces=np.take_along_axis(v,cyclic,axis=1)
    order=np.lexsort(faces.T[::-1])
    loop=(order[:,None]*3+cyclic[order]).ravel()
    out={}
    for k,(name,a) in result.items():
        if name=='PolygonVertexIndex':a=faces[order]
        elif name=='Edges':
            # The flat integer is a reference into the original loop table.
            x=v.ravel()[a]
            y=v.ravel()[3*(a//3)+(a+1)%3]
            edges=np.sort(np.c_[x,y],axis=1)
            a=edges[np.lexsort(edges.T[::-1])]
        elif name in ('Tangents','Binormals','NormalsIndex','NormalIndex','UVIndex','ColorIndex'):
            a=a.reshape(len(loop),-1)[loop]
        elif name in ('Smoothing','Materials') and len(a)>1:
            if len(a)!=len(order):raise ValueError(name)
            a=a[order]
        out[k]=a
    return out
if mode=='drum':
    script=root/'Tools/LMG201_MW19_Game_20261222/export_lmg201_drum_v2.py'
    # Substitute the input master and output directory in memory. The canonical
    # shape and UV layers are the only inputs to rebake, no scene, VSE or render.
    model=weapons/'M4A1_MW19_20261217/Game_R6/DrumV2_MW19/DrumV2_MW19_Master.blend'
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(model),link=False) as (source,dest):
        dest.objects=['SM_DrumV2_MW19_Canonical']
    canon=dest.objects[0]
    if not canon or canon.library or canon.data.library:raise ValueError('Missing or linked drum')
    if any(Path(bpy.path.abspath(lib.filepath)).resolve()!=model.resolve() for lib in bpy.data.libraries):raise ValueError('Unexpected library')
    images=[]
    for image in list(bpy.data.images):
        if image.source!='FILE':continue
        # Redirect each shared image before any material use.
        images.append(image.name)
        tex=model.parent/'Textures4K'/(image.name+'.png')
        if not tex.is_file():raise ValueError(image.name)
        image.filepath=str(tex)
    if len(images)!=6:raise ValueError(images)
    tree=ast.parse(script.read_text(encoding='utf-8-sig'))
    tree.body=[x for x in tree.body if not isinstance(x,ast.Assign) or x.targets[0].id not in ('MASTER_V2','OUT_DIR','OUT_RECEIPT')]
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
    if 'open_mainfile' not in ast.unparse(fn.body[0]):raise ValueError('Changed drum author')
    fn.body.pop(0)
    ns={'__name__':'__main__','OUT_DIR':root,'OUT_RECEIPT':root/'drum.json','MASTER_V2':model}
    exec(compile(tree,str(script),'exec'),ns)
    for image in bpy.data.images:
        if image.source=='FILE':
            image.filepath='//'+Path(image.filepath).relative_to(root).as_posix()
    bpy.ops.wm.save_as_mainfile(filepath=str(root/'QJB201_DrumV2.blend'),compress=True,relative_remap=False)
    (root/'materials.json').write_text(json.dumps(dict(images=images,linked_object=bool(canon.library),linked_mesh=bool(canon.data.library))))
elif mode=='compare':
    reference=root.parent/'reference'
    report={}
    for f in sorted(reference.glob('*.fbx')):
        out=root/f.name if 'LargeDrum' in f.name else weapons/'M249TacticalSeat_20261227/Game_R1'/f.name
        old,new=arrays(f),arrays(out)
        diff=sorted(set(new)^set(old))
        items={}
        for key in new.keys() & old.keys():
            a,b=old[key],new[key]
            if a.dtype!=b.dtype or a.shape!=b.shape:
                diff.append(key)
                continue
            err=float(np.abs(a.astype('f8')-b).max(initial=0))
            tangent=any(s in key for s in ['/Tangents','/Binormals'])
            if not err <= (1e-5 if tangent else 0):diff.append(key)
            items[key]=dict(count=int(b.size),max_abs=err,sha256=hashlib.sha256(b.tobytes()).hexdigest())
        report[f.name]=dict(arrays=items,different=diff)
    (root.parent/'fbx.json').write_text(json.dumps(report,indent=2))
    if not report or any(r['different'] for r in report.values()):raise ValueError('FBX arrays differ')
else:raise ValueError(mode)
