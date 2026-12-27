"""Minimize sections by packing groups of compatible finishes. UV0 retains its metre scale. UV1.x tags a palette strip."""
from pathlib import Path
import sys,json,math,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import *
from frames import export_frame
bpy.ops.wm.read_factory_settings(use_empty=True)
sources={'Fitted':'QuietEvening_Fitted','Household':'QuietEvening','Promenade':'MullionsAndFerryHalls','Seawall':'TideLineGalleries','Garden':'EmbankmentAndSignals'}
coast=['Frame','Champagne','Quartz','Beacon','Arbor','Signal','Vermilion']
home=['Clay','Indigo','Celadon','Paper','Tan','Ochre','Black','Bronze']
directory=base/'Unified';directory.mkdir(exist_ok=True)
records={};materials={};seen=set()
for folder,filename in sources.items():
    tags=coast if folder in ('Promenade','Seawall','Garden') else home
    kind='WeatherTrim' if tags==coast else 'Glaze'
    rows=read(base/folder/'meshes.json')
    names=[n for n,row in rows.items() if n not in seen and len(set(row['roles'])&set(tags))>=2]
    seen.update(rows)
    with bpy.data.libraries.load(str(base/folder/(filename+'.blend')),link=False) as (src,dst):
        dst.objects=list(names)
    for obj in dst.objects:
        n=obj.name
        if n not in names:raise ValueError((n,names))
        bpy.context.collection.objects.link(obj)
        mesh=obj.data
        roles=[slot.material.name.split('.')[0]for slot in obj.material_slots]
        slots=[kind if name in tags else name for name in roles]
        unique=list(dict.fromkeys(slots))
        uv1=mesh.uv_layers.new(name='FinishLookup',do_init=False)
        uv0=mesh.uv_layers[0]
        ids=[]
        for f in mesh.polygons:
            index=f.material_index;ids.append(unique.index(slots[index]))
            tag=tags.index(roles[index]) if roles[index] in tags else 0
            # Positive scale prevents tangent rotation. Keep face UV derivatives well conditioned.
            uv=[uv0.data[t].uv.copy() for t in f.loop_indices]
            x0=min(v.x for v in uv);y0=min(v.y for v in uv)
            scale=.66/max(max(v.x-x0 for v in uv),max(v.y-y0 for v in uv),.001)
            for idx,v in zip(f.loop_indices,uv):uv1.data[idx].uv=(tag+.157+(v.x-x0)*scale,.157+(v.y-y0)*scale)
        mesh.materials.clear()
        for mat in unique:
            if mat not in materials:materials[mat]=bpy.data.materials.get(mat) or bpy.data.materials.new(mat)
            mesh.materials.append(materials[mat])
        for f,index in zip(mesh.polygons,ids):f.material_index=index
        mesh.uv_layers.active_index=0;mesh.uv_layers[0].active_render=True;mesh.update()
        key='SM_A24_'+n
        corrected=export_frame(obj,key,directory)
        records[n]=dict(file=key+'.fbx',roles=unique,tris=len(mesh.polygons),basis_corners=corrected,source=folder,before=roles,palette=kind)
        if len(mesh.polygons)!=rows[n]['tris']:raise RuntimeError(n)
write(directory/'meshes.json',records)
write(directory/'palettes.json',dict(WeatherTrim=coast,Glaze=home))
bpy.ops.wm.save_as_mainfile(filepath=str(directory/'SurfaceGroups.blend'),compress=True)
print('AP24 packed',len(records),sum(len(d['before']) for d in records.values()),sum(len(d['roles']) for d in records.values()))
