"""Continuous mucosal return at both lid pivots and rigid link bones."""
from mathutils import Vector
from math import sin,pi
from detail_v8_anatomy import weights,smooth,Sculpt
from serpent_v12_mesh import commit
import bpy,bmesh,json

def hinge(obj):
    sc=Sculpt(obj)
    bm=sc.bm
    # Extend the actual oral charts around both lips and into the existing outer cheek.
    for sign in (-1,1):
        edge=sorted([v for v in bm.verts if v.is_boundary and v.link_faces and v.link_faces[0].material_index==2
                     and v.co.x*sign>37.9 and v.co.y>-74 and 132.98<v.co.z<164.3],key=lambda v:v.co.z)
        # Walk in topology order (the lower tooth cuff is not necessarily monotone in z).
        pool=set(edge)
        v=min(edge,key=lambda v:v.co.y)
        row=[]
        while v in pool:
            row.append(v)
            pool.remove(v)
            nb=[e.other_vert(v) for e in v.link_edges if e.is_boundary and e.other_vert(v) in pool]
            if not nb:break
            v=nb[0]
        if len(row)<5:raise RuntimeError('Incomplete commissure')
        prev=row
        intervals=[0.]
        for l,r in zip(row,row[1:]):intervals.append(intervals[-1]+(r.co-l.co).length)
        for step in range(1,9):
            t=step/8
            dest=[]
            for j,v in enumerate(row):
                p=v.co.copy()
                z=p.z
                influence=smooth(133,138,z)*(1-smooth(158,165,z))
                # A rolled outer edge bridging the crack between y=-61 and the hinge flesh.
                # The posterior edge follows the hinge's weight transition as the lid opens.
                dx=sign*(42.02+.32*sign)
                p.x+=(dx-p.x)*t+.74*sign*sin(t*pi)*influence
                p.y+=t*(-52.0-p.y)*(.23+.77*influence)
                p.z+=.37*sin(pi*t)*sin(.52*z+sign)
                lid=v[sc.dw].get(sc.groups['chest_lid'],0.)
                lid+=(smooth(145.0,153.8,z)-lid)*smooth(.14,.86,t)
                dest.append(sc.vert(p,weights('chest_lower','chest_lid',lid)))
            for j in range(len(row)-1):
                a,b=prev[j],prev[j+1]
                order=[a,b,dest[j+1],dest[j]]
                s0=.161+(step-1)*.0054
                s1=s0+.0054
                tex=[(s0,.038+.0065*intervals[j]),(s0,.038+.0065*intervals[j+1]),
                     (s1,.038+.0065*intervals[j+1]),(s1,.038+.0065*intervals[j])]
                if bm.edges.get((a,b)).link_loops[0].vert==a:
                    order.reverse();tex.reverse()
                sc.face(order,tex,2)
            prev=dest
    commit(sc)

def bind(arm,obj,links,out):
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    bpy.context.view_layer.objects.active=arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb=arm.data.edit_bones
    meta=[]
    for i,(p,t,w,r,skin) in enumerate(links):
        name=f'iron_{i:02}'
        bone=eb.new(name)
        bone.head=p
        bone.tail=p+t*2.1
        bone.parent=eb[max(skin,key=skin.get)]
        bone.use_connect=False
        meta.append(dict(name=name,skin=skin))
    bpy.ops.object.mode_set(mode='OBJECT')
    for link in meta:obj.vertex_groups.new(name=link['name'])
    (out/'links.json').write_text(json.dumps(meta,indent=2))
    return [(p,t,w,r,{meta[i]['name']:1.}) for i,(p,t,w,r,sk) in enumerate(links)]

def rig_master(obj,links):
    import chain_v11
    sc=Sculpt(obj)
    rm=[v for v in sc.bm.verts if v.link_faces and v.link_faces[0].material_index==3 and
        any(lp[sc.uv].uv.x>.75 for lp in v.link_loops)]
    bmesh.ops.delete(sc.bm,geom=rm,context='VERTS')
    commit(sc)
    chain_v11.emit(obj,links,3)
