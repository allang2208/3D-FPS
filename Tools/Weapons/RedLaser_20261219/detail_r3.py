"""R3 contact surfaces. Executed in memory for both R1 high and R2 production tessellation.
All coordinates in this pass are in the master's mm space, before the weapon transform.
"""
import bpy, bmesh, math, re
from math import pi, tau, sin, cos, sqrt
from collections import defaultdict
from mathutils import Vector

def base(o):
    return re.sub(r'\.\d+$','',o.name)

def pt(ax,d,u,v):
    return ((d,u,v),(u,d,v),(u,v,d))[ax]

def solid(name, coll, vertices, rings, n, finishes, smooth=False):
    faces=[(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i)
           for k in range(rings-1) for i in range(n)]
    faces += [list(range(n-1,-1,-1)),list(range((rings-1)*n,rings*n))]
    me=bpy.data.meshes.new(name)
    me.from_pydata(vertices,[],faces);me.update()
    obj=bpy.data.objects.new(name,me);coll.objects.link(obj)
    for m in dict.fromkeys(finishes):me.materials.append(m)
    for i,poly in enumerate(me.polygons):
        idx=i//n if i<(rings-1)*n else (rings-1 if i==len(faces)-2 else rings)
        poly.material_index=me.materials.find(finishes[idx].name)
        poly.use_smooth=idx<rings-1
    bm=bmesh.new();bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    for edge in bm.edges:
        if not edge.is_manifold:continue
        a,b=edge.verts
        same_ring=a.index//n==b.index//n
        if smooth:
            edge.smooth=not same_ring or a.index//n not in (0,rings-1)
        else:
            edge.smooth=not same_ring or edge.calc_face_angle(0)<.15
    bm.to_mesh(me);bm.free()
    return obj

def install(high):
    sc=bpy.context.scene
    cat={int(c.name[:2]):c for c in sc.collection.children if c.name[:2].isdigit()}
    mats={int(m.name[:2]):m for m in bpy.data.materials if m.name[:2].isdigit()}
    for o in list(sc.objects):
        if base(o) in {'Tread','Tail grip','Bore','Countersink','Six lobe  /  captive'}:
            bpy.data.objects.remove(o,do_unlink=True)
    # Keep the control within the original silhouette by setting back just the
    # rubber face. Its seat and the concentric metal guard remain untouched.
    tail=sc.objects['Rear plunger']
    for p in tail.data.vertices:
        if p.co.x>41:p.co.x=41.93
    tail.data.update()
    elastomer=mats[5].copy();elastomer.name='18  /  EPDM  •  raised ribs'
    bs=elastomer.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(.014,.016,.018,1)
    for nd in elastomer.node_tree.nodes:
        if nd.type=='MAP_RANGE':
            nd.inputs['To Min'].default_value=.52;nd.inputs['To Max'].default_value=.70
    def ridge(label,ax,base_d,center,length,width,height,collection):
        # Rounded racetrack section. Shoulders transition into a narrower, slightly flattened crown.
        k=10 if high else 4
        stations=[(-.10,1.),(.045,.99),(.45,.885),(.72,.79),(.91,.62),(.98,.43),(1,.27)]
        if not high:stations=[stations[i] for i in (0,2,3,4,6)]
        vv=[];half=(length-width)/2
        for frac,r in stations:
            for sign in (1,-1):
                for i in range(k+1):
                    a=i*pi/k
                    uv=(center+sign*width*.5*r*cos(a),sign*(half+width*.5*r*sin(a)))
                    vv.append(pt(ax,base_d+frac*height,*uv))
        o=solid(label,cat[collection],vv,len(stations),2*(k+1),[elastomer]*(len(stations)+1),True)
        o['lathe']=[-2,2*(k+1),half,width,height]
        o['relief_mm']=height
    for s in (-1,1):
        for j in range(3):
            ridge('Crown tread',2,14.88,1+s*(3.99+1.52*j),8.30-.86*j,1.055,.76,5)
    for i in range(-4,5):
        ridge('Plunger tread',0,41.93,i*1.39,2*sqrt(44-(i*1.39)**2),.995,.66,6)

    # All depths are measured from the actual host face. The seat is cut before the
    # annular lip and the recessed cap are added. The socket has real walls and a floor.
    holes=defaultdict(list)
    def fastener(ax,u,v,surface,sg,r,phase,collection,hosts):
        n=72 if high else (36 if r>2 else 24)
        rows=[(1.025,-.79,0),(1.020,-.046,0),(.985,.009,0),
              (.892,-.086,0),(.881,-.41,0),(.802,-.41,0),
              (.799,-.274,0),(.726,-.205,0),(.442,-.205,.067),
              (.375,-.272,.067),(.365,-.619,.065),(.312,-.674,.056)]
        shift=phase/6
        vv=[]
        for radius,h,wave in rows:
            for j in range(n):
                a=tau*j/n
                rho=r*(radius+wave*(cos(6*a)+.115*cos(12*a)))
                vv.append(pt(ax,surface+sg*h*r,u+rho*cos(a+shift),v+rho*sin(a+shift)))
        seq=[2,3,3,2,7,2,3,3,3,2,2,7,7]
        obj=solid('Recessed socket',cat[collection],vv,len(rows),n,[mats[i] for i in seq])
        obj['lathe']=[-1,n,r,sg,ax]
        obj['cap_setback_mm']=r*.205;obj['socket_depth_mm']=r*.469
        for name in hosts:holes[name].append((ax,u,v,surface,sg,r))
    for side in (-1,1):
        for x,z in ((-24.8,-7.2),(26.45,6.43),(25.45,-6.45)):
            fastener(1,x,z,side*14.60,side,1.28,x,2,['Long shell'])
        for z in (-8.57,8.57):
            fastener(0,side*8.62,z,-40.18,-1,1.125,side*8.62+z,3,['Optical hood'])
        for j,x in enumerate((-5.02,6.98)):
            fastener(2,x,7.99*side,14.,1,.847,side*j+.72,5,['Long shell'])
        for z in (-8.79,8.79):
            fastener(0,side*8.92,z,35.86,1,1.03,z,6,['Rear shoulder'])
        for x in (-14.32,14.32):
            # The screw crosses the washer, moving jaw and central rail body.
            washer=min((o for o in cat[7].objects if base(o)=='Thrust washer'),
                       key=lambda a:(sum((p.co for p in a.data.vertices),Vector())/len(a.data.vertices)-Vector((x,side*10.55-.49,-22.73))).length)
            backing=['Jaw  /  '+str(side),washer.name,'Longitudinal rail bracket']
            backing.extend(o.name for o in cat[7].objects if base(o)=='Print' and o.data.vertices[0].co.y*side>0)
            fastener(1,x,-22.73,side*11.04-.49,side,2.37,x,7,backing)

    bpy.context.view_layer.update()
    for name,cuts in holes.items():
        o=sc.objects[name]
        # Retain the original profile bevels before cutting. Keep the new shoulder
        # independent of Blender's shortest-edge bevel limit on the shared case.
        bpy.context.view_layer.objects.active=o
        for m in list(o.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
        n=48 if high else 20
        verts=[];faces=[]
        for ax,u,v,d,s,r in cuts:
            b=len(verts)
            for h in (-.84,.46):
                for j in range(n):
                    a=tau*j/n
                    verts.append(pt(ax,d+s*h*r,u+r*.996*cos(a),v+r*.996*sin(a)))
            faces.extend((b+j,b+(j+1)%n,b+(j+1)%n+n,b+j+n) for j in range(n))
            faces.extend((list(range(b+n-1,b-1,-1)),list(range(b+n,b+n*2))))
        me=bpy.data.meshes.new('Seat cutters')
        me.from_pydata(verts,[],faces);me.update()
        bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
        tool=bpy.data.objects.new('Bores',me)
        o.users_collection[0].objects.link(tool)
        m=o.modifiers.new('Counterbores','BOOLEAN');m.solver='EXACT';m.operation='DIFFERENCE';m.object=tool
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.data.objects.remove(tool,do_unlink=True)
        bpy.data.meshes.remove(me)
    sc['revision']='R3  /  Raised rubber buttons and recessed drive hardware'
