import bpy,numpy as np
def inspect(me):
    me.calc_loop_triangles();me.calc_tangents()
    a=me.uv_layers.active.data
    uv=np.empty(len(a)*2,'f');a.foreach_get('uv',uv)
    vi=np.empty(len(a),'i');me.loops.foreach_get('vertex_index',vi)
    ps=np.empty(len(me.vertices)*3,'f');me.vertices.foreach_get('co',ps)
    faces=np.array([t.loops[:] for t in me.loop_triangles])
    mats=np.array([t.material_index for t in me.loop_triangles])
    p=ps.reshape(-1,3)[vi[faces]];u=uv.reshape(-1,2)[faces]
    surf=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)
    d=u[:,1]-u[:,0];e=u[:,2]-u[:,0];det=abs(d[:,0]*e[:,1]-d[:,1]*e[:,0])
    tangent=np.empty(len(a)*3,'f');me.loops.foreach_get('tangent',tangent)
    bad=(np.linalg.norm(tangent.reshape(-1,3)[faces],axis=2)<.9).any(axis=1)
    for j in np.where(bad)[0][:6]:
        print('SLIVER',j,surf[j],det[j],np.linalg.norm(p[j,0]-p[j,1]),np.linalg.norm(p[j,1]-p[j,2]),np.linalg.norm(p[j,2]-p[j,0]))
    for mi,ma in enumerate(me.materials):
        m=mats==mi
        if m.any():print('Surface',me.name,ma.name,m.sum(),(bad&m).sum(),(m&(surf<1e-15)).sum(),(m&(det<1e-14)).sum(),det[m].min(),flush=True)
    me.free_tangents()
if __name__=='__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from paths import *
    bpy.ops.wm.open_mainfile(filepath=str(ART/'Fittings_R1/AP725_Fittings.blend'),load_ui=False)
    for k in ('RL01','FL01','BL01','Collar'):
        for o in bpy.data.collections['AP7 | '+k].objects:
            if o.type=='MESH' and 'saddle' not in o.name and k!='Collar':inspect(o.data)
