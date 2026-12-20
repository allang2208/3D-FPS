"""One local skin correction. At rest the mantle inherits the exact coffer delta."""
from pathlib import Path
import bpy,bmesh,json
from detail_v8_anatomy import smooth
from serpent_v12_mesh import oral,neck,roots
import chain_v11
import export_chest_serpent_ue5_fbx as e

def support_geometry():
    # Reuse V12's independent budgets for tongue, lining and roots, plus V13 iron tessellation.
    bpy.ops.wm.open_mainfile(filepath=str(e.SRC_ROOT/'V11_20261219/BlenderMaster/ChestSerpent_V11_cm.blend'))
    collar,frames=neck(bpy.data.objects['SK_ChestSerpentMimic'])
    links=[(p,t,w,r,{f'iron_{i:02}':1.0}) for i,(p,t,w,r,sk) in enumerate(frames)]
    return collar,links

def attach(arm,obj):
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    bpy.context.view_layer.objects.active=arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb=arm.data.edit_bones
    child=eb.new('reveal_mantle')
    child.parent=eb['chest_lower']
    child.head=(0,-37,122)
    child.tail=(0,-27,122)
    bpy.ops.object.mode_set(mode='OBJECT')
    group=obj.vertex_groups.new(name='reveal_mantle')
    parent=obj.vertex_groups['chest_lower']
    mask={i for p in obj.data.polygons if p.material_index in (0,1) for i in p.vertices}
    for i in mask:
        v=obj.data.vertices[i]
        x,y,z=v.co
        blend=smooth(-42,-32,y)*(1-smooth(28,36,abs(x)))
        if blend<.0001:continue
        g={a.group:a.weight for a in v.groups}
        if parent.index not in g:continue
        g[group.index]=blend*g[parent.index]
        g[parent.index]*=1-blend
        keep=sorted(g.items(),key=lambda kv:-kv[1])[:4]
        total=sum(w for j,w in keep)
        for j in list(g):
            obj.vertex_groups[j].remove([i])
        for j,w in keep:
            if w>0:obj.vertex_groups[j].add([i],w/total,'REPLACE')
    obj.data.update()

def export(arm,obj,out,collar,links):
    e.EXP_CHAR_DIR=out/'Exports/Character'
    e.EXP_CHAR_DIR.mkdir(exist_ok=True,parents=True)
    field=e.SRC_ROOT/'V14_20261219/mouth_cm.npz'
    parts=[]
    def simplify(mesh,lod):
        # Keep the tongue as one island with an independent reduction budget. No spatial cuts.
        # Group 0 is teeth and chest; group 4 includes only the new Y-shaped tongue.
        levels=[(.37,.15,.056),(.34,.145,.055),(.52,.27,.145),(.30,.123,.058),(.76,.46,.23)]
        source=mesh.data
        assembled=bmesh.new()
        counts=[]
        tongue={g.index for g in mesh.vertex_groups if g.name.startswith('tongue_')}
        for part,ratios in enumerate(levels):
            if part in (2,3):
                counts.append(0)
                continue
            bm=bmesh.new()
            bm.from_mesh(source)
            deform=bm.verts.layers.deform.active
            uv=bm.loops.layers.uv.active
            def label(v):
                if not v.link_faces:return -1
                m=v.link_faces[0].material_index
                # Skip the master iron. Re-tessellate the continuous link paths after reduction.
                if m==3 and any(l[uv].uv.x>.75 for l in v.link_loops):return 5
                return 4 if m==2 and tongue.intersection(v[deform].keys()) else m
            cut=[v for v in bm.verts if label(v)!=part]
            bmesh.ops.delete(bm,geom=cut,context='VERTS')
            temp=source.copy()
            bm.to_mesh(temp)
            bm.free()
            mesh.data=temp
            dec=mesh.modifiers.new('Local budget','DECIMATE')
            dec.ratio=ratios[lod]
            dec.decimate_type='COLLAPSE'
            dec.use_collapse_triangulate=True
            bpy.ops.object.modifier_apply(modifier=dec.name)
            assembled.from_mesh(mesh.data)
            counts.append(len(mesh.data.loop_triangles))
            used=mesh.data
            mesh.data=source
            bpy.data.meshes.remove(used)
        assembled.normal_update()
        assembled.to_mesh(source)
        assembled.free()
        source.update()
        oral(mesh,field,lod)
        counts[2]=len(source.loop_triangles)-sum(counts)
        roots(mesh,collar,lod)
        counts[3]=len(source.loop_triangles)-sum(counts)
        chain_v11.emit(mesh,links,lod)
        counts.append(len(source.loop_triangles)-sum(counts))
        parts.append(counts)
        print('LOD part budgets',lod,counts,flush=True)
    lods=e.export_lods(arm,obj,reduce_mesh=simplify)
    return lods
