"""Consolidate numeric finish IDs while retaining the original per-corner material unwrap in the source files."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from architecture import *
from palette import *
from frames import export_frame
def pack(folder,name,only=None):
    dst=base/folder
    dst.mkdir(exist_ok=True)
    records={}
    for o in list(bpy.context.scene.objects):
        if o.type!='MESH' or (only and o.name not in only):continue
        m=o.data;key=o.name
        orig=[x.name.split('.')[0]for x in m.materials]
        from contact import fields
        # Keep the finish ID at UV1 and append the exposure/contact data at UV2.
        roles=list(dict.fromkeys(identity(v)for v in orig))
        uv=m.uv_layers[0]
        tags=m.uv_layers.new(name='FinishID',do_init=False);uv=m.uv_layers[0]
        fields(m,key,orig)
        uv=m.uv_layers[0];tags=m.uv_layers[1]
        indices=[];counts={};deg=0
        for f in m.polygons:
            tag=orig[f.material_index]
            indices.append(roles.index(identity(tag)))
            counts[tag]=counts.get(tag,0)+1
            index=channel(tag)
            coords=[uv.data[l].uv.copy()for l in f.loop_indices]
            area=abs((coords[1]-coords[0]).cross(coords[2]-coords[0]))
            if area<1e-13:deg+=1
            lower=[min(t[j]for t in coords)for j in [0,1]]
            gain=.62/max(max(t[j]-lower[j] for t in coords for j in [0,1]),.00025)
            for l,v in zip(f.loop_indices,coords):
                tags.data[l].uv=(index+.16+gain*(v.x-lower[0]),.16+gain*(v.y-lower[1]))
                if tag in FIN:uv.data[l].uv=v/FIN[tag][2]
        m.uv_layers.active_index=0;m.uv_layers[0].active_render=True;m.uv_layers[0].name='SurfaceUV'
        m.materials.clear()
        for role in roles:m.materials.append(bpy.data.materials.get(role) or bpy.data.materials.new(role))
        for f,i in zip(m.polygons,indices):f.material_index=i
        m.update()
        n='SM_A27_'+key
        corrected=export_frame(o,n,dst)
        records[key]=dict(file=n+'.fbx',roles=roles,tris=len(m.polygons),materials=counts,uv0_zero_area=deg,basis_corners=corrected)
    write(dst/'meshes.json',records)
    bpy.ops.wm.save_as_mainfile(filepath=str(dst/(name+'.blend')),compress=True)
    print('AP27 authored',name,len(records),sum(a['tris']for a in records.values()),'triangles',sum(a['uv0_zero_area']for a in records.values()),'degenerate UVs')
