"""Non-destructive assembly for UE. Run with the saved R2 master, background Blender 5.1."""
from pathlib import Path
import bpy,bmesh,sys,json
from mathutils import Vector as V
from math import sin,cos,pi,tau
dest=Path(sys.argv[-1]);src=Path(bpy.data.filepath).parent
assembly=json.loads((src/'Assembly.json').read_text())['parts']
source={key:[ob for ob in bpy.context.scene.objects if ob.get('export_group')==key] for key in assembly}
controls={}
def label(s):return 'FVector('+', '.join(f'{x:.6f}' for x in s)+')'
def ue(v):return V((v.x,-v.y,v.z))
def hull(name,index,points):
    mesh=bpy.data.meshes.new('UCX_'+name+'_%02d'%index)
    bm=bmesh.new()
    for p in points:bm.verts.new(p)
    bmesh.ops.convex_hull(bm,input=list(bm.verts))
    bm.to_mesh(mesh);bm.free()
    ob=bpy.data.objects.new(mesh.name,mesh);bpy.context.scene.collection.objects.link(ob);ob.select_set(True)
def collision(name):
    # The lancet really is open, even for projectiles. No solid box over the plumb, halo or silk.
    hull(name,0,[(143.4*cos((j+.5)*pi/4),143.4*sin((j+.5)*pi/4),z) for z in (-3.,63.7) for j in range(8)])
    def width(z):return 98.-.148*(z-66.)
    def loft(i,z0,z1,sign=0,slot0=0.,slot1=0.):
        ring=[]
        for z,slot in [(z0,slot0),(z1,slot1)]:
            w=width(z);d=w*.815;c=w*.128+1.6
            half=[(slot,-d),(w-c,-d),(w,-d+c),(w,d-c),(w-c,d),(slot,d)]
            for s in ([sign] if sign else [-1,1]):
                for x,y in (half if sign else half[1:-1]):ring.append((y,-s*x,z))
        hull(name,i,ring)
    loft(1,63.,145.)
    for j,s in enumerate([-1,1]):
        loft(2+j*3,145.,420.,s,28.3,22.2)
        loft(3+j*3,420.,454.,s,22.2,16.2)
        loft(4+j*3,454.,488.,s,16.2,.3)
    loft(8,488.,588.)
    hull(name,9,[(x,y,588.) for x in (-18.,18.) for y in (-22.,22.)]+[(0.,0.,640.)])
def export(key,data):
    name=data['mesh'];origin=V(data['assembly_blender_cm'])
    objs=source[key]
    bpy.ops.object.select_all(action='DESELECT')
    for i,ob in enumerate(sorted(objs,key=lambda q:q.name)):
        ob.select_set(True)
        if key.startswith('Veil'):
            me=ob.data
            strip=int(ob.name.split()[-1])-1
            # The R2 veil has 56 intervals down the warp, 16 across. UV0/1 stay untouched.
            attr=me.uv_layers.new(name='UV2_Silk')
            for loop in me.loops:
                row,col=divmod(loop.vertex_index,17)
                attr.data[loop.index].uv=(row/56.,1.-(2.*(strip%2)+col/16.))
            controls[strip]=[ue(ob.matrix_world@me.vertices[17*row+col].co) for row in range(0,57,8) for col in (0,16)]
            me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
    active=objs[0];bpy.context.view_layer.objects.active=active
    if len(objs)>1:bpy.ops.object.join()
    m=active.data;m.transform(active.matrix_world);active.matrix_world.identity()
    active.location=(0,0,0);active.name=name;m.name=name
    for v in m.vertices:v.co-=origin
    bm=bmesh.new();bm.from_mesh(m)
    # The sculpted moss and bent wire have sub-millimetre cones. Weld only the subpixel
    # poles on the fixed export copy. UV loop data remains split across seams.
    if key=='Obelisk':
        bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.005)
    bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.003 if key=='Obelisk' else .001)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.calc_area()<(.00056 if key=="Obelisk" else .000026)],context='FACES')
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
    bm.normal_update()
    primary=bm.loops.layers.uv['UV0_Surface']
    polar=0
    for f in bm.faces:
        a,b,c=f.loops;uv=a[primary].uv.copy()
        if key=='Obelisk':
            ab=b[primary].uv-uv;ac=c[primary].uv-uv
            det=abs(ab.cross(ac))
            spacing=max((b.vert.co-a.vert.co).length,(c.vert.co-a.vert.co).length,(c.vert.co-b.vert.co).length)
            slender=2*f.calc_area()/max(.001,spacing)
            if min(ab.length,ac.length,(ab-ac).length)<.00008 or det<1.2e-7 or slender<.017:
                # Keep chart centroid and handedness, giving tiny triangles a stable minimum UV frame.
                center=(uv+b[primary].uv+c[primary].uv)/3.
                right=(ab if ab.length>.00001 else V((1.,0.))).normalized()
                across=V((-right.y,right.x))*(1 if ab.cross(ac)>0 else -1)
                step=max(.00045,min(.00105,ab.length))
                a[primary].uv=center-(right+across)*step/3.
                b[primary].uv=a[primary].uv+right*step
                c[primary].uv=a[primary].uv+across*step
                uv=a[primary].uv.copy()
                f.smooth=False
                polar+=1
        if abs((b[primary].uv-uv).cross(c[primary].uv-uv))<1.1e-8:
            b[primary].uv=uv+V((.00037,0));c[primary].uv=uv+V((0,.00037))
        if f.calc_area()<.006 or any(not v.is_manifold or v.normal.dot(f.normal)<.30 for v in f.verts):f.smooth=False
    for e in bm.edges:
        if not e.is_manifold or e.calc_face_angle(0.)>.91:e.smooth=False
    print('Near-pole UV frames',polar,flush=True)
    bm.to_mesh(m);bm.free();m.update()
    m.uv_layers.active_index=0;m.uv_layers[0].active_render=True
    if key=='Obelisk':
        # Where an end-cap corner collapsed into one UV pole, keep an independent sub-texel frame.
        m.calc_tangents(uvmap='UV0_Surface')
        singular={i//3 for i,loop in enumerate(m.loops) if loop.tangent.length<.95 or abs(loop.normal.dot(loop.tangent))>.02}
        print("Pole corners",len(singular),flush=True)
        m.free_tangents()
        for num in singular:
            poly=m.polygons[num]
            poly.use_smooth=False
            a,b,c=poly.loop_indices
            u=m.uv_layers[0].data
            q=(u[a].uv+u[b].uv+u[c].uv)/3.
            u[a].uv=q+V((-.00019,-.00019))
            u[b].uv=q+V((.00019,-.00019))
            u[c].uv=q+V((-.00019,.00019))
        m.update()
        collision(name)
    bpy.ops.export_scene.fbx(filepath=str(dest/(name+'.fbx')),use_selection=True,apply_scale_options='FBX_SCALE_UNITS',
                         mesh_smooth_type='FACE',use_tspace=True,bake_anim=False,path_mode='RELATIVE')
    print('HC',name,len(m.polygons),flush=True)
for key,group in assembly.items():export(key,group)
s='// Generated by ConfluenceObelisk/GameR3/export.py. R2 rest rails in UE cm from the paving center.\n'
s+='namespace HedgeCourtBind\n{\n'
s+='static const FVector Anchor[2] = {'+', '.join(label(assembly[k]['assembly_ue_cm']) for k in ('Veil_L','Veil_R'))+'};\n'
s+='static const FVector Plumb = '+label(assembly['Pendulum']['assembly_ue_cm'])+';\n'
s+='static const FVector Points[4][16] = {\n'
for i in range(4):
    s+='    {\n'
    for j in range(8):s+='        '+label(controls[i][2*j])+', '+label(controls[i][2*j+1])+',\n'
    s+='    },\n'
s+='};\n}\n'
(dest/'HedgeCourtSilkRest.inl').write_text(s)
