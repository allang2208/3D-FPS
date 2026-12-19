from pathlib import Path
import bpy,numpy as np,sys
tool=Path(__file__).resolve().parent;pr=tool.parents[1];out=pr/'Work'/tool.name;prior=out.parent/'G18X13_20261218'
src=prior/'Export/Single/G18_X13_Single.blend'
bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False)
sc=bpy.context.scene;rig=next(o for o in sc.objects if o.type=='ARMATURE')
names=np.load(prior/'rig.npz')['names'].tolist()
D={}
for ob in [o for o in sc.objects if o.type=='MESH']:
    geo=ob.data;geo.calc_loop_triangles();label=ob.name
    vi=np.array([l.vertex_index for l in geo.loops]);tri=np.array([list(t.loops) for t in geo.loop_triangles])
    co=np.array([(rig.matrix_world.inverted()@ob.matrix_world)@v.co for v in geo.vertices])*100.
    uv=np.array([x.uv[:]for x in geo.uv_layers.active.data])
    normals=np.array([x.vector[:]for x in geo.corner_normals]);wt=np.zeros((len(co),len(names)),'f')
    for v in geo.vertices:
        for g in v.groups:
            key=ob.vertex_groups[g.group].name
            if key in names:wt[v.index,names.index(key)]=g.weight
    print(label,len(co),len(tri),[names[i] for i in np.flatnonzero(wt.sum(0))][:8],wt.sum(1).min(),(wt>0).sum(1).max(),flush=True)
    for k,v in dict(vi=vi,tri=tri,co=co,uv=uv,no=normals,wt=wt).items():D[label+'_'+k]=v
print('rig',rig.matrix_world)
np.savez(out/'geometry.npz',**D)
