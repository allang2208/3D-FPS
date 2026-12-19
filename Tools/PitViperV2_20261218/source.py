"""Read the original bind, named mechanical parts and contact surfaces, in local mm."""
from pathlib import Path
from mathutils import Matrix
import bpy, json, numpy as np
here=Path(__file__).resolve().parent;project=here.parents[1];job=project/'Work'/here.name
sources=project/'SourceAssets';source=sources/'PitViper2011Integration20261002'
def open_base(side):
    folder=source/('Single' if side=='single' else 'Dual/'+side)
    path=folder/('PitViper2011_'+side+'_Editable.blend')
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
    bpy.context.preferences.filepaths.save_version=0
    name=Path(json.load(open(folder/'authoring.json',encoding='utf8'))['mesh']).stem
    return bpy.data.objects[name]
def geometry(r):
    root=r.data.bones['WPN_root'].matrix_local
    link=root.inverted()@r.matrix_world.inverted()
    out={}
    arms=[]
    for ob in list(bpy.context.scene.objects):
        if ob.type!='MESH':continue
        if ob.get('inspect_skin_source') or 'Manny' in ob.material_slots[0].name:
            arms.append((ob.name,[l.name for l in ob.data.uv_layers],len(ob.data.vertices)));continue
        mesh=ob.data;mesh.calc_loop_triangles()
        v=np.array([link@ob.matrix_world@a.co for a in mesh.vertices])*1000
        f=np.array([tuple(t.vertices) for t in mesh.loop_triangles])
        name=ob.name.removeprefix('PitViper2011_')
        out[name]=dict(slot=ob.material_slots[0].name,bone=ob.vertex_groups[0].name,v=v.tolist(),f=f.tolist())
        print(name,ob.vertex_groups[0].name,ob.material_slots[0].name,len(f),v.min(0).round(2),v.max(0).round(2),flush=True)
    print('ARM_UV',arms)
    return out
def main():
    r=open_base('single')
    parts=geometry(r)
    anchors={b.name:list((r.data.bones['WPN_root'].matrix_local.inverted()@b.matrix_local).translation*1000) for b in r.data.bones if b.name.startswith('WPN_')}
    (job/'parts.json').write_text(json.dumps(parts),encoding='utf8')
    (job/'anchors.json').write_text(json.dumps(anchors,indent=2),encoding='utf8')
if __name__=='__main__':main()
