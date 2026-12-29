"""R5 art to runtime LOD0. Refit only the dense strips; preserve original bone-local interfaces."""
from math import cos,sin,pi
import bpy,bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def simplify(lines,eps):
    """Common section indices for all stripes. Limit deviation of every rail, not only its centre."""
    a=np.asarray(lines,dtype=np.float64).reshape(len(lines),-1,3)
    keep={0,len(a)-1};todo=[(0,len(a)-1)]
    while todo:
        i,j=todo.pop()
        if j<=i+1:continue
        ab=a[j]-a[i];p=a[i+1:j]-a[i]
        fraction=np.clip((p*ab).sum(2)/np.maximum((ab*ab).sum(1),1e-18),0,1)
        d=((p-fraction[:,:,None]*ab)**2).sum(2).max(1)
        k=int(d.argmax())
        if d[k]>eps*eps:
            mid=i+1+k;keep.add(mid);todo.extend(((i,mid),(mid,j)))
    return sorted(keep)

def reduced_curve(obj,key):
    data=obj.data
    if len(data.splines)!=1 or data.splines[0].type!='POLY':return
    sp=data.splines[0]
    if sp.use_cyclic_u:return
    coords=[tuple(p.co) for p in sp.points]
    quality=.019 if key=='Satin heel piping' else .006 if key in ('Glass seam','Index','Surface highlight') else .003
    indices=simplify([p[:3] for p in coords],quality)
    if len(indices)==len(coords):return
    data.splines.remove(sp)
    sp=data.splines.new('POLY');sp.points.add(len(indices)-1)
    for p,i in zip(sp.points,indices):p.co=coords[i]

def replace(o,vertices,faces,indices,smooth=True):
    old=o.data
    new=bpy.data.meshes.new(old.name+' / retopo')
    new.from_pydata(vertices,[],faces)
    for m in old.materials:new.materials.append(m)
    for i,f in enumerate(new.polygons):
        f.material_index=indices[i];f.use_smooth=smooth and len(f.vertices)<=4
    new.update();o.data=new

def barrel(o):
    # Keep every profile step and the twelve flutes. Stitch dense cut rings into sparse circular rings.
    old=o.data;stride=288
    assert len(old.vertices)%stride==0
    rows=len(old.vertices)//stride
    v=[];faces=[];styles=[];prev=[]
    for row in range(rows):
        point=lambda k:old.vertices[row*stride+k].co
        radii=[point(k).x**2+(point(k).z-26.0918)**2 for k in range(24)]
        fluted=max(radii)-min(radii)>.04
        samples=([k for k in range(stride) if k%24 in (0,4,5,7,8,9,12,15,16,17,19,20)]
                 if fluted else list(range(0,stride,6)))
        cur=[(k,len(v)+j) for j,k in enumerate(samples)]
        v.extend(tuple(point(k)) for k in samples)
        cur.append((stride,cur[0][1]))
        if row:
            a=b=0
            while a<len(prev)-1 or b<len(cur)-1:
                qa=prev[a+1][0] if a+1<len(prev) else stride+1
                qb=cur[b+1][0] if b+1<len(cur) else stride+1
                lo=max(prev[a][0],cur[b][0])
                hi=min(qa,qb)
                if qa==qb:f=(prev[a][1],prev[a+1][1],cur[b+1][1],cur[b][1])
                elif qa<qb:f=(prev[a][1],prev[a+1][1],cur[b][1])
                else:f=(prev[a][1],cur[b+1][1],cur[b][1])
                faces.append(f)
                styles.append(old.polygons[(row-1)*stride+(lo+hi-1)//2].material_index)
                a+=int(qa<=qb);b+=int(qb<=qa)
        prev=cur
    faces.append(tuple(p[1] for p in prev[:-1]));styles.append(old.polygons[-1].material_index)
    replace(o,v,faces,styles)

def paddle(o):
    src=o.data;w=15
    rows=np.array([tuple(v.co) for v in src.vertices]).reshape(-1,w,3)
    keep=simplify(rows,.012)
    fs=[];ms=[]
    for i in range(len(keep)-1):
        for j in range(w-1):
            a=i*w+j
            fs.append((a,a+w,a+w+1,a+1))
            ms.append(src.polygons[keep[i]*(w-1)+j].material_index)
    replace(o,rows[keep].reshape(-1,3).tolist(),fs,ms)

def tiny_capsule(o):
    old=o.data
    if len(old.vertices)!=80 or len(old.polygons)!=42:return False
    # Chamfered miniature strokes. Retain tangent points on each of the four arcs.
    ids=[i*10+j for i in range(4) for j in (0,4,9)]
    n=len(ids)
    verts=[tuple(old.vertices[i+offset].co) for offset in (0,40) for i in ids]
    fs=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    fs+=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    if old.polygons[0].normal.x>0:fs=[tuple(reversed(f)) for f in fs]
    replace(o,verts,fs,[0]*len(fs),False)
    for mod in o.modifiers:
        if mod.type=='BEVEL':mod.segments=1
    return True

def lettering(o):
    # Retain the original outline, counters and front surface. Replace the rounded side stacks
    # of each tiny solid glyph with a single wall following its boundary.
    source=o.data
    cap=max(v.co.z for v in source.vertices)
    bottom=min(v.co.z for v in source.vertices)
    faces=[f for f in source.polygons if f.normal.z>.9999 and min(source.vertices[i].co.z for i in f.vertices)>cap-.0001]
    if not faces:raise RuntimeError('Missing inlay face '+o.name)
    used=sorted({i for f in faces for i in f.vertices})
    mapping={a:i for i,a in enumerate(used)}
    m=bpy.data.meshes.new('VB05 letters')
    m.from_pydata([tuple(source.vertices[i].co) for i in used],[],[tuple(mapping[i] for i in f.vertices) for f in faces])
    bm=bmesh.new();bm.from_mesh(m)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00001)
    bm.normal_update()
    # The embossed ink is shallower than its smallest stroke. Reduce points only on straight contours.
    bmesh.ops.dissolve_limit(bm,angle_limit=.003,verts=list(bm.verts),edges=list(bm.edges),use_dissolve_boundaries=False)
    for _ in range(5):
        spare=set()
        for v in bm.verts:
            if not v.is_boundary or len(v.link_edges)!=2:continue
            a,b=(edge.other_vert(v) for edge in v.link_edges)
            if a in spare or b in spare:continue
            chord=b.co-a.co
            if chord.length<.0001:continue
            t=(v.co-a.co).dot(chord)/chord.length_squared
            if 0<t<1 and (v.co-a.co-chord*t).length*o.matrix_world.to_scale().x<.004:spare.add(v)
        if not spare:break
        bmesh.ops.dissolve_verts(bm,verts=list(spare),use_face_split=False,use_boundary_tear=False)
    boundary=[e for e in bm.edges if e.is_boundary]
    if not boundary:bm.free();return False
    result=bmesh.ops.extrude_edge_only(bm,edges=boundary)
    low=[v for v in result['geom'] if isinstance(v,bmesh.types.BMVert)]
    bmesh.ops.translate(bm,verts=low,vec=Vector((0,0,bottom-cap)))
    bm.normal_update();bm.to_mesh(m);bm.free()
    m.materials.append(source.materials[0]);m.update()
    print('VB05 Inlay',o.name,len(faces),len(m.loop_triangles),len(source.loop_triangles),flush=True)
    if len(m.loop_triangles)>len(source.loop_triangles)*.224:return False
    o.data=m;return True

def prepare(o,key):
    if o.type=='CURVE':
        if key=='VB / Bow face':
            for spline in list(o.data.splines):
                coords=[tuple(p.co) for p in spline.points]
                sample=simplify([c[:3] for c in coords]+[coords[0][:3]],.013)[:-1]
                if len(sample)<4:continue
                o.data.splines.remove(spline)
                pick=o.data.splines.new('POLY');pick.points.add(len(sample)-1)
                for point,k in zip(pick.points,sample):point.co=coords[k]
                pick.use_cyclic_u=True
        else:reduced_curve(o,key)
        return True
    if key.startswith('R5 • Terminal'):
        barrel(o);return True
    if key=='R4 / Satin paddle skin':
        paddle(o);return True
    if key.startswith('Etching /'):return lettering(o)
    if key in ('VB / Wing grooves','VB / R5 / Gauge','VB / R5 / Dark tick','VB / Micro ridges',
               'VB / Jade fibre','VB / Dark core','VB / Light falloff','VB / End key','VB / Satin track'):
        if tiny_capsule(o):return True
    if key=='Rakers':return False
    if key in ('Bubble','Rim glint'):
        # Limit segments on inclusions smaller than the etched index marks.
        n=12 if o.scale.y>.21 else (9 if key=='Bubble' else 7)
        pts=[(1.,0.,0.)]
        for x in (.54,-.13):
            r=(1.-x*x)**.5
            pts.extend((x,r*cos(2*pi*j/n),r*sin(2*pi*j/n)) for j in range(n))
        fs=[]
        for i in range(n):
            a=1+i;b=1+(i+1)%n
            fs.extend([(0,a,b),(a,a+n,b+n,b)])
        replace(o,pts,fs,[0]*len(fs));return True
    if key in ('Decorative collar','Luminous polished inlay'):
        # The collar backs are hidden by their neighbours; use one curved tangent belt per colour band.
        # Retain round caps as the component can still be seen from above.
        me=o.data;z0=min(v.co.z for v in me.vertices);z1=max(v.co.z for v in me.vertices)
        radius=max(v.co.xy.length for v in me.vertices)
        n=28 if key=='Decorative collar' else 48
        lip=min(.08,(z1-z0)*.21)
        steps=[(z0,radius-lip),(z0+lip,radius),(z1-lip,radius),(z1,radius-lip)]
        points=[(r*cos(i*2*pi/n),r*sin(i*2*pi/n),z) for z,r in steps for i in range(n)]
        faces=[tuple(reversed(range(n))),tuple(range(3*n,4*n))]
        for j in range(3):
            for i in range(n):
                a=j*n+i;b=j*n+(i+1)%n
                faces.append((a,b,b+n,a+n))
        o.modifiers.clear()
        replace(o,points,faces,[0]*len(faces))
        return True
    return False

# Per-piece error budget in R5 art space. An unfit candidate is discarded.
def protected_edges(me):
    bm=bmesh.new();bm.from_mesh(me);bm.normal_update()
    ids=set()
    for edge in bm.edges:
        if (not edge.is_manifold or not edge.smooth or edge.seam or
            edge.link_faces[0].material_index!=edge.link_faces[1].material_index or edge.calc_face_angle(0)>.52):
            ids.update(v.index for v in edge.verts)
    bm.free();return ids

def surface(me):
    return BVHTree.FromPolygons([v.co for v in me.vertices],[tuple(t.vertices) for t in me.loop_triangles],all_triangles=True)

def deviation(src,tree,tolerance):
    worst=0
    used={i for t in src.loop_triangles for i in t.vertices}
    for group in ((src.vertices[i] for i in used),src.loop_triangles):
        for item in group:
            p=item.co if hasattr(item,'co') else item.center
            dist=tree.find_nearest(p,tolerance)[3]
            if dist is None:return None
            worst=max(worst,dist)
    return worst

def bounded_collapse(me,eps,tag):
    # Collapse an interior vertex *onto an existing neighbour*. Keep sharp edges, openings
    # and all material seams fixed. Reject candidates with a folded or degenerate face.
    # Use Blender's evaluated loop triangulation, including the source's choice of quad diagonals.
    split=bpy.data.meshes.new('R5 exact triangles')
    split.from_pydata([tuple(v.co) for v in me.vertices],[],[tuple(t.vertices) for t in me.loop_triangles])
    for mat in me.materials:split.materials.append(mat)
    for f,t in zip(split.polygons,me.loop_triangles):
        src=me.polygons[t.polygon_index]
        f.use_smooth=src.use_smooth;f.material_index=src.material_index
    bm=bmesh.new();bm.from_mesh(split);bpy.data.meshes.remove(split)
    locked=protected_edges(me)
    bm.normal_update()
    bm.verts.ensure_lookup_table()
    protected={bm.verts[i] for i in locked}
    for edge in bm.edges:
        if not edge.is_manifold or not edge.smooth or edge.seam or edge.calc_face_angle(0)>.48 or len({f.material_index for f in edge.link_faces})>1:
            protected.update(edge.verts)
    # The original loop normals on hard faces are retained per corner, independent of remeshing.
    corners={}
    for t in me.loop_triangles:
        for idx,li in zip(t.vertices,t.loops):
            corners.setdefault(idx,[]).append((t.normal.copy(),me.corner_normals[li].vector.copy()))
    original=surface(me)
    # Track original samples around every proposed edit. Do not let the error
    # of several individually acceptable collapses accumulate across the same patch.
    samples=[me.vertices[i].co.copy() for i in corners]+[f.center.copy() for f in me.loop_triangles]
    best=None
    for iteration in range(8):
        scored=[]
        for v in bm.verts:
            if v in protected or not v.is_manifold or len(v.link_edges)<3:continue
            adj=set(e.other_vert(v) for e in v.link_edges)
            for w in adj:
                if sum(int(e.other_vert(w) in adj) for e in w.link_edges)!=2:continue
                d=w.co-v.co
                if max(abs(d.dot(f.normal)) for f in v.link_faces)>eps*.65:continue
                valid=True;error=0.
                for f in v.link_faces:
                    if w in f.verts:continue
                    loop=next(l for l in f.loops if l.vert==v)
                    a,b=loop.link_loop_next.vert.co,loop.link_loop_prev.vert.co
                    n=(a-w.co).cross(b-w.co)
                    if n.length_squared<1.e-14 or n.normalized().dot(f.normal)<.989:
                        valid=False;break
                    worst=abs(n.normalized().dot(d))
                    if worst>eps*.75:valid=False;break
                    error=max(error,worst)
                if valid:scored.append((error+d.length*.0001,v.index,w.index,v,w))
        chosen={};frozen=set()
        for _,_,_,v,w in sorted(scored,key=lambda a:a[:3]):
            if v in frozen or w in frozen:continue
            chosen[v]=w
            frozen.update(e.other_vert(v) for e in v.link_edges)
            frozen.update(e.other_vert(w) for e in w.link_edges)
        if iteration==0:tag['proposed']=len(chosen)
        if not chosen:break
        bm.verts.index_update()
        for attempt in range(4):
            candidate=bm.copy();candidate.verts.ensure_lookup_table()
            pairs={candidate.verts[v.index]:candidate.verts[w.index] for v,w in chosen.items()}
            bmesh.ops.weld_verts(candidate,targetmap=pairs)
            candidate.normal_update()
            tree=BVHTree.FromBMesh(candidate)
            bad=[p for p in samples if tree.find_nearest(p,eps)[3] is None]
            bad.extend(f.calc_center_median() for f in candidate.faces if original.find_nearest(f.calc_center_median(),eps)[3] is None)
            if iteration==0 and attempt==0:tag['rejected_samples']=len(bad)
            if not bad:
                if best:best.free()
                best=candidate
                bmesh.ops.weld_verts(bm,targetmap=chosen)
                bm.normal_update()
                break
            candidate.free()
            for point in bad:
                pick=min(chosen,key=lambda v:(v.co-point).length_squared,default=None)
                if not pick:break
                protected.add(pick)
                chosen.pop(pick)
            if not chosen:break
        if not chosen:break
    if best is not None:
        bm.free();bm=best
    bm.verts.index_update()
    points=[tuple(v.co) for v in bm.verts]
    polys=[tuple(v.index for v in f.verts) for f in bm.faces]
    mats=[f.material_index for f in bm.faces]
    smooth=[f.smooth for f in bm.faces]
    bm.free()
    tag['end_tris']=len(polys)
    if len(polys)>=len(me.loop_triangles)*.986:return me
    trial=bpy.data.meshes.new('VB05 constrained')
    trial.from_pydata(points,[],polys)
    for mat in me.materials:trial.materials.append(mat)
    trial.polygons.foreach_set('material_index',mats)
    trial.polygons.foreach_set('use_smooth',smooth)
    trial.update()
    err=deviation(trial,original,eps)
    inv=deviation(me,surface(trial),eps)
    if err is None or inv is None:
        bpy.data.meshes.remove(trial)
        return me
    # Only accepted endpoint locations are used. Match the original normal by triangle orientation.
    ids={tuple(me.vertices[i].co):i for i in corners}
    normals=[]
    for f in trial.polygons:
        for vi in f.vertices:
            options=corners[ids[points[vi]]]
            normals.append(max(options,key=lambda pair:pair[0].dot(f.normal))[1])
    trial.normals_split_custom_set(normals)
    tag.update(surface_error=round(max(err,inv),6),method='endpoint')
    return trial

def refit(me,key,record):
    # Never apply global simplification to the hands, base chassis or entire assembled receiver.
    tris=len(me.loop_triangles)
    if tris<165 or not key.startswith(('PV2 /','SM_PitViper','VB /','Cabochon','Rakers')):return me
    if key.startswith(('VB / Satin incision','VB / R5 / Gauge','VB / Wing grooves','VB / Micro ridges','VB / R5 / Dark tick')):return me
    if key in ('PV2 / Sight bead','PV2 / Barrel insert','PV2 / Top round base','PV2 / Top round cap'):return me
    if key.startswith('SM_PitViper'):ratios=(.54,.74,.86);eps=.018
    elif key.startswith('PV2 /'):
        ratios=(.47,.64,.80,.91)
        eps=.016 if key in ('PV2 / Slide and sights','PV2 / Factory compensator','PV2 / Magazine shoe','PV2 / Trigger') else .028
    elif key=='Cabochon':ratios=(.23,.44,.58);eps=.044
    elif key=='Rakers':ratios=(.57,.75);eps=.016
    else:ratios=(.29,.47,.64,.82);eps=.018
    frozen=protected_edges(me)
    record['fixed']=len(frozen)
    record['positions']=len(me.vertices)
    original=surface(me)
    work=bpy.data.objects.new('LOD0 fit',me)
    bpy.context.scene.collection.objects.link(work)
    modifier=work.modifiers.new('Constrained interior','DECIMATE')
    if frozen and len(frozen)<len(me.vertices):
        group=work.vertex_groups.new(name='Perimeter')
        group.add(list(frozen),1.,'REPLACE')
        modifier.vertex_group=group.name
        modifier.invert_vertex_group=True
        modifier.vertex_group_factor=500
    modifier.use_collapse_triangulate=True
    output=me
    original_materials={f.material_index for f in me.polygons}
    for target in ratios:
        modifier.ratio=target
        deps=bpy.context.evaluated_depsgraph_get()
        trial=bpy.data.meshes.new_from_object(work.evaluated_get(deps),depsgraph=deps)
        good=(len(trial.loop_triangles)<.98*tris and original_materials=={f.material_index for f in trial.polygons})
        if good:
            err=deviation(trial,original,eps)
            if err is not None:
                inv=deviation(me,surface(trial),eps)
                if inv is not None:
                    # Keep open borders and all hard seams in their exact original locations.
                    locations={tuple(v.co) for v in trial.vertices}
                    record['moved_protected']=sum(tuple(me.vertices[i].co) not in locations for i in frozen)
                    if not record['moved_protected']:
                        record['surface_error']=round(max(err,inv),6)
                        output=trial;break
        bpy.data.meshes.remove(trial)
    bpy.data.objects.remove(work,do_unlink=True)
    if key.startswith(('PV2 /','SM_PitViper')) and tris>=750:
        end_stats={}
        candidate=bounded_collapse(me,eps,end_stats)
        if tris>2000:print('VB05 fit',key,end_stats,flush=True)
        if len(candidate.loop_triangles)<len(output.loop_triangles):
            output=candidate
            record.update(end_stats)
        elif candidate!=me:bpy.data.meshes.remove(candidate)
    return output
