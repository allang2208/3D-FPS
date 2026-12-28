"""Local surface fit of the recessed screw beside the heel. All coordinates are R1 artwork units."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from rear import *

def contact(bvh,p,n):
    point=bvh.ray_cast((p+12*n)*.001,-n)[0]
    if point is None:raise ValueError('Outside crescent yoke')
    return point*1000

def fit(parts,bvh,s):
    r=5.08
    x,z=452.15,-9.65
    C=contact(bvh,Vector((x,15*s,z)),Vector((0,s,0)))
    sample=[]
    for radius in (.45*r,.88*r,r):
        for k in range(96):
            a=k*pi/48
            Q=C+Vector((radius*cos(a),0,radius*sin(a)))
            sample.append(tuple(contact(bvh,Q,Vector((0,s,0)))-C))
    # Least squares over the complete footprint, not the highest surface point.
    _,_,axes=np.linalg.svd(np.asarray(sample),full_matrices=False)
    N=Vector(axes[-1]).normalized()
    if N.y*s<0:N.negate()
    U=(Vector((1,0,0))-N*N.x).normalized()
    V=U.cross(N).normalized()*s
    group=[o for o in parts if centre(o).y*s>0]
    ring=next(o for o in group if o.name.startswith('X • Counterbore'))
    old_h=min(s*(ring.matrix_world@v.co).y*1000 for v in ring.data.vertices)+.56*r
    def h(du,dv):
        a=C+U*du+V*dv
        return (contact(bvh,a,N)-a).dot(N)
    edge=[h(r*cos(k*pi/72),r*sin(k*pi/72)) for k in range(144)]
    depth=max(-.23,min(-.1,float(np.median(edge))*.74))
    for ob in group:
        inv=ob.matrix_world.inverted()
        for v in ob.data.vertices:
            q=ob.matrix_world@v.co*1000
            du,dv=q.x-450.8,q.z+5.
            level=s*q.y-old_h
            # The drive, brass inlay and witness marks stay rigid. Only the
            # outer seat flares to the exact surface around its circumference.
            offset=depth+level
            if ob==ring:
                row=v.index//72
                face=h(du,dv)
                if row==0:offset=face-.82
                elif row==1:offset=face-.42
                elif row==2:offset=face-.095
                elif row==3:offset=face+.046
                elif row==4:offset=max(offset,face+.105)
            v.co=inv@((C+U*du+V*dv+N*offset)*.001)
        ob.data.update()
    return C,N,U,V,depth

def sink(sc,host,frames):
    # Blind relief only in the AP725 decorative outer shell. No donor parts change.
    vs=[];faces=[];m=96
    for C,N,U,V,t in frames:
        base=len(vs)
        for h in (t-1.15,t+2.75):
            for i in range(m):
                theta=i*2*pi/m
                vs.append((C+N*h+4.96*(U*cos(theta)+V*sin(theta)))*.001)
        for i in range(m):
            a=base+i;b=base+(i+1)%m
            faces.append((a,b,b+m,a+m))
        faces.extend([tuple(reversed(range(base,base+m))),tuple(range(base+m,base+2*m))])
    import bmesh
    temp=bpy.data.meshes.new('Heel seat guide')
    temp.from_pydata(vs,[],faces);temp.update()
    bm=bmesh.new();bm.from_mesh(temp)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(temp);bm.free()
    guide=bpy.data.objects.new('Heel seat guide',temp)
    sc.collection.objects.link(guide)
    # Preserve the original interpolated shading across the convex surface.
    host.data.normals_split_custom_set([n.vector[:] for n in host.data.corner_normals])
    op=host.modifiers.new('Inset seats','BOOLEAN')
    op.object=guide;op.operation='DIFFERENCE';op.solver='EXACT'
    bpy.context.view_layer.objects.active=host
    bpy.context.view_layer.update()
    if 'FINISHED' not in bpy.ops.object.modifier_apply(modifier=op.name):
        raise RuntimeError('Could not form seats')
    bpy.data.objects.remove(guide,do_unlink=True)
    bpy.data.meshes.remove(temp)

def revise():
    sc=open_master(OLD)
    parts,dots=lookup(sc)
    if len(parts)!=12 or len(dots)!=44:raise RuntimeError('Expected unmodified Modern_R2')
    # The rubber side is continuous in R2. Both the oval overlays and their
    # separate dark centres can be removed without a patch or a texture edit.
    for o in dots:bpy.data.objects.remove(o,do_unlink=True)
    host=sc.objects['X • Crescent yoke']
    tree=BVHTree.FromObject(host,bpy.context.evaluated_depsgraph_get())
    frames=[fit(parts,tree,s) for s in (-1,1)]
    sink(sc,host,frames)
    sc['AP725_release']='Modern_R3  /  玄羽 · 素面肩垫'
    bpy.context.view_layer.objects.active=sc.objects['00 • 725 | 配件切换']
    bpy.context.view_layer.update()
    sc.render.filepath='//725_X_R3'
    bpy.ops.wm.save_as_mainfile(filepath=str(NEW),compress=True)
    (OUT/'revision.json').write_text(json.dumps(dict(base=OLD.name,master=NEW.name,
        removed_oval_pairs=len(dots)//2,changed_fastener_objects=[o.name for o in parts],
        frames=[dict(centre=list(c),outward=list(n),inset=d) for c,n,u,v,d in frames]),
        indent=2,ensure_ascii=False),encoding='utf8')
    print('R3 saved',NEW,flush=True)
def plates():
    # Use the two R2 cameras pointed out by the user, on the saved editable copy.
    open_master(NEW)
    sc=stage();sc.view_settings.exposure=-.32;sc.render.use_persistent_data=False
    for label,point,eye,width,size,roll in [
        ('Heel',(388,0,-15),(.365,-1,.205),291,(2460,1492),3),
        ('Seat',(373,0,8),(.165,-1,.16),184,(1910,1050),4)]:
        place(sc,point,eye,width,size,roll)
        sc.cycles.samples=36
        sc.render.filepath=str(REV/(label+'.png'))
        bpy.ops.render.render(write_still=True)
if __name__=='__main__':
    if '--plates-only' not in sys.argv:revise()
    plates()
