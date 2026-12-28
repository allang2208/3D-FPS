"""Convert damaged donor triangles only in the 725 output copy. Retain all good corner normals and UVs."""
import bpy,sys,math
from pathlib import Path
from mathutils import Vector
def repair(me):
    me.calc_loop_triangles()
    src=me.uv_layers.active.data
    pts=[v.co.copy() for v in me.vertices];corners=[n.vector.copy() for n in me.corner_normals]
    original=[c.uv.copy() for c in src];indices=[];surfaces=[];normal=[];uv=[]
    tiny=bad=0
    for f in me.loop_triangles:
        ids=f.vertices[:];li=f.loops[:]
        a,b,c=(pts[i] for i in ids)
        n=(b-a).cross(c-a)
        longest=max((b-a).length,(a-c).length,(b-c).length)
        if n.length < longest*.00000018 or (longest>.02 and n.length<longest*.000004):
            tiny+=1;continue
        u,v,w=(original[i] for i in li)
        ab,ac=v-u,w-u
        denom=abs(ab.x*ac.y-ab.y*ac.x)
        if denom<1.e-12 or denom<1.e-5*ab.length*ac.length:
            # Collapsed UV on donor cap or wall: keep sampling its original colour.
            center=(u+v+w)/3.
            r=.55/4096.
            u=center+Vector((-r,-r));v=center+Vector((r,-r));w=center+Vector((0.,r))
            bad+=1
        n.normalize()
        normal.extend(corners[i] if corners[i].length>.8 and abs(corners[i].dot(n))>.005 else n for i in li)
        uv.extend((u,v,w));indices.append(ids);surfaces.append(f.material_index)
    new=bpy.data.meshes.new(me.name+'_Fitted')
    new.from_pydata(pts,[],indices);new.update()
    for m in me.materials:new.materials.append(m)
    new.polygons.foreach_set('material_index',surfaces);new.polygons.foreach_set('use_smooth',[True]*len(surfaces))
    layer=new.uv_layers.new(name='UVMap');layer.data.foreach_set('uv',[v for pt in uv for v in pt])
    new.normals_split_custom_set(normal)
    print('Local repair',me.name,tiny,'degenerate geometry,',bad,'UVs',flush=True)
    # Separate only the remaining collapsed tangent fans at bevel seams.
    for attempt in range(3):
        new.calc_tangents()
        fans=[p for p in new.polygons if any(new.loops[j].tangent.length<.9 for j in p.loop_indices)]
        if not fans:break
        new.free_tangents()
        for p in fans:
            ind=p.loop_indices
            mid=sum((layer.data[l].uv.copy() for l in ind),Vector((0,0)))/3.
            r=(.59+attempt*.17)/4096
            for j,corner in enumerate(ind):
                uv[corner]=mid+Vector((math.cos(1.2+2*math.pi*j/3),math.sin(1.2+2*math.pi*j/3)))*r
                layer.data[corner].uv=uv[corner]
                normal[corner]=p.normal.copy()
        new.update()
        new.normals_split_custom_set(normal)
    new.free_tangents()
    return new
