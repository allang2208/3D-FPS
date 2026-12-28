"""Editing-only quad strips. Never affect the paired render or shipped triangles."""
import bpy,bmesh,numpy as np
from paths_r import *
def add_controls(ob,k):
    parts=read(W/(k+'-parts.json'))
    d=np.load(W/(k+'-lo.npz'))
    g=d['g'];f=d['f']
    if len(f)!=len(ob.data.polygons):raise ValueError(k)
    for p in parts:
        ids=np.unique(f[g==p['group']])
        if not len(ids):continue
        vg=ob.vertex_groups.new(name=p['name']);vg.add(ids.tolist(),1.,'REPLACE')
    if k=='BL01':return
    # Restore authored quad adjacency around sleeves and washers. Split off the
    # unbaked edit cage because a different triangulation invalidates TBN frames.
    mesh=ob.data.copy();edit=ob.copy();edit.data=mesh
    edit.name='Profile controls • '+k
    edit['Purpose']='Editable loops. Repack Projection UVs and rebake after reshaping.'
    if 'Triangles' in edit:del edit['Triangles']
    mesh.uv_layers.remove(mesh.uv_layers['Projection'])
    for i,m in enumerate(mesh.materials):
        mesh.materials[i]=bpy.data.materials['Reference • '+m.name]
    bm=bmesh.new();bm.from_mesh(mesh);bm.faces.ensure_lookup_table();bm.faces.index_update()
    to_join=[]
    for p in parts:
        if p['method']!='profile':continue
        faces=np.flatnonzero(g==p['group']);ids=np.unique(f[faces])
        # The regular strips always precede the two closing triangle fans.
        cells=f[faces[:2]].ravel()
        n=int(cells.max()-cells.min()-1)
        if n<6 or len(ids)%n!=0:continue
        for u in range(0,min(2*(len(ids)-n),len(faces)-1),2):
            a,b=bm.faces[int(faces[u])],bm.faces[int(faces[u+1])]
            if a.material_index!=b.material_index:continue
            both=set(a.edges).intersection(b.edges)
            if len(both)==1:
                e=next(iter(both))
                if e.is_manifold:to_join.append(e)
    bmesh.ops.dissolve_edges(bm,edges=to_join,use_verts=False,use_face_split=False)
    bm.to_mesh(mesh);bm.free();mesh.update()
    edit['Profile quads']=sum(len(p.vertices)==4 for p in mesh.polygons)
    edit.hide_render=True
    group=bpy.data.collections.new('02 • Edit cage only • hidden')
    bpy.context.scene.collection.children.link(group);group.objects.link(edit);group.hide_render=True;group.hide_viewport=True
    print('Quads',k,edit['Profile quads'],flush=True)
