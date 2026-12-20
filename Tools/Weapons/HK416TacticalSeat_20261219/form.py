"""Offline HK416 artwork: use original sculpting frame, retain the native emissive sockets and export through the existing skeleton bind space."""
from pathlib import Path
import sys,math,bpy,bmesh,json,numpy as np
from mathutils import Matrix,Vector
from math import cos,sin,tau,pi
src,work,batch,prod=map(lambda v:Path(v).resolve(),sys.argv[sys.argv.index('--')+1:][:4])
root=Path(__file__).resolve().parents[3]
native=root/'SourceAssets/DualTactical20261008/HK416NativeRailCorrection'
frames=json.loads((native/'frames.json').read_text());g=Matrix(frames['asset_to_gun']);B=Matrix(frames['runtime_opposite_blender'])
meta=json.loads((native/'manifest.json').read_text())
bpy.context.preferences.filepaths.save_version=0
def save_surface(o):
    me=o.data;me.calc_loop_triangles()
    v=np.array([tuple(o.matrix_world@a.co*1000.) for a in me.vertices])
    f=np.array([list(a.vertices) for a in me.loop_triangles])
    return v,f
def blank():bpy.ops.wm.read_factory_settings(use_empty=True)
def outline(u,z,w,h,r):
    a=u-w/2;b=u+w/2;c=z-h/2;d=z+h/2
    return [(a+r,c),(b-r,c),(b,c+r),(b,d-r),(b-r,d),(a+r,d),(a,d-r),(a,c+r)]
def circle(y,z,r,N=28):return [(y+r*cos(tau*j/N),z+r*sin(tau*j/N)) for j in range(N)]
swatches={'Fe':(.02,.02,.318,.481),'Ti':(.029,.534,.477,.972),'Steel':(.383,.023,.478,.219),'Black':(.381,.285,.48,.473),'Lip':(.522,.283,.974,.471),'Gold':(.78,.137,.981,.22)}
# Units in these functions are the coordinate values of the game art asset.
def obj(label,rows,k='Fe',bevel=.12,axis=0,closed=False,normal=1):
    V=[];T=[];count=len(rows[0][1])
    for i,(d,ring) in enumerate(rows):
        V.extend([(d,y,z) if axis==0 else (y,d,z) for y,z in ring])
        if i or closed:
            a=i*count;prev=((i-1)%len(rows))*count
            T.extend([[prev+j,prev+(j+1)%count,a+(j+1)%count,a+j] for j in range(count)])
    if not closed:T.extend([list(range(count-1,-1,-1)),list(range(len(V)-count,len(V)))])
    me=bpy.data.meshes.new(label);me.from_pydata(V,[],T);me.update()
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    if bevel:
        edges=[e for e in bm.edges if e.is_manifold and e.calc_face_angle(0)>.37]
        bmesh.ops.bevel(bm,geom=edges,offset=bevel,segments=2,clamp_overlap=True,affect='EDGES',profile=.5)
    bmesh.ops.triangulate(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
    uv=me.uv_layers.new(name='UVMap')
    P=np.array([tuple(v.co) for v in me.vertices])
    lo=P.min(0);span=P.max(0)-lo
    u,v,r,t=swatches[k]
    for poly in me.polygons:
        norm=np.array(poly.normal)
        idx=int(abs(norm).argmax());a,b=((1,2),(2,0),(0,1))[idx]
        for j in poly.loop_indices:
            vtx=P[me.loops[j].vertex_index]-lo
            uv.data[j].uv=(u+(r-u)*(.06+.88*(vtx[a]/span[a] if norm[idx]>0 else 1-vtx[a]/span[a])),v+(t-v)*(.06+.88*vtx[b]/span[b]))
    me.update()
    o=bpy.data.objects.new(label,me);bpy.context.collection.objects.link(o)
    return o
def add(label,P,a,b,k='Fe',bevel=.12,normal=1):return obj(label,[(a,P),(b,P)],k,bevel,normal=normal)
# The flat center land joins the real clamp shoulders. The two keyed flanks remain distinct.
for side in (1,2):
    blank()
    fn=native/'Exports'/f'HK416-flashlight-{side}.fbx'
    bpy.ops.import_scene.fbx(filepath=str(fn),use_anim=False)
    lamp=next(o for o in bpy.context.scene.objects if o.type=='MESH')
    t=g@(B if side==2 else Matrix.Identity(4));sg=1 if side==1 else -1
    M=Matrix.Scale(1000.,4)@t@lamp.matrix_world
    inv=M.inverted()
    mesh=lamp.data
    # Keep shell, glass, tail, switches and sockets untouched. Reform the two original swept jaw ends.
    original=np.array([tuple(M@v.co) for v in mesh.vertices])
    x,y,z=original.T;x=x*sg
    active=(x<34.512)&(y>223.)&(y<273.3)&(np.abs(z-79.13)>7.44)&(np.abs(z-79.13)<13.41)
    for j in np.flatnonzero(active):
        a,b,c=original[j];a*=sg
        q=abs(c-79.13);f=np.clip((34.5-a)/2.72,0.,1.)
        f=f*f*(3.-2*f)
        # Curve over the tooth return rather than sinking the jaw tips into the solid rail.
        nc=79.13+np.sign(c-79.13)*(q+(11.41-q+.344*(q-7.42))*f)
        na=a+max(0.,32.1-a)*.43
        mesh.vertices[int(j)].co=inv@Vector((sg*na,b,nc))
    mesh.update()
    slot=next(m for m in mesh.materials if 'Glass' not in m.name)
    shoe=add('HK416 • bearing insert',outline(248.23,79.13,44.2,15.16,1.64),31.591*sg,35.91*sg,'Fe',.27)
    # Short wing roots join the pressure shoe to the native flanks.
    pads=[shoe]
    for i in (-1,1):
        pads.append(add('HK416 • jaw shoulder',outline(248.23,79.13+i*9.48,43.1,5.45,1.1),31.93*sg,35.11*sg,'Fe',.23))
    bpy.ops.object.select_all(action='DESELECT')
    lamp.select_set(True);bpy.context.view_layer.objects.active=lamp
    for pad in pads:
        pad.data.transform(inv)
        pad.matrix_world=lamp.matrix_world
        pad.data.materials.append(slot);pad.data.uv_layers[0].name=mesh.uv_layers[0].name
        pad.select_set(True)
    bpy.ops.object.join()
    lamp.name=f'SM_flashlight_{side}'
    lamp.data.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(src/f'HK416_lamp_{side}.blend'),relative_remap=True,compress=True)
    bpy.ops.object.select_all(action='DESELECT');lamp.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(src/f'SM_flashlight_{side}.fbx'),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',use_tspace=True,bake_anim=False,add_leaf_bones=False)
    blank()
    bpy.ops.import_scene.fbx(filepath=str(src/f'SM_flashlight_{side}.fbx'),use_anim=False)
    check=next(o for o in bpy.context.scene.objects if o.type=='MESH')
    v,f=save_surface(check)
    np.savez(work/f'light{side}.npz',p=v,f=f)
    print('LAMP',side,len(f),v.min(0),v.max(0),flush=True)
# New Blender layer follows the existing right forged-carbon accent, preserving the pulse and the integrated muzzle.
base=prod/'HK416SilentHunter_20261214/Blend/HK416_SilentHunter_V7_Editable.blend'
bpy.ops.wm.open_mainfile(filepath=str(base),load_ui=False,use_scripts=False)
m=bpy.data.objects['SH_Handguard_Details'].data.materials[0]
before=set(bpy.data.objects)
Y=186.;Z=81.1
def deck(name,width,h,corner,a,b,k,r):return add(name,outline(Y,Z,width,h,corner),a,b,k,r)
deck('SH • rib socket',90.6,15.82,4.1,24.98,27.44,'Ti',.32)
deck('SH • black relief',89.22,15.12,3.95,27.29,27.89,'Black',.124)
deck('SH • shoulder',88.64,14.59,3.54,27.78,28.72,'Fe',.234)
deck('SH • undercut',69.3,15.62,1.28,28.38,30.27,'Fe',.143)
profile=[(28.7,-7.47),(29.8,-7.47),(31.38,-10.31),(32.44,-10.31),(34.34,-8.41),(34.34,8.41),(32.44,10.31),(31.38,10.31),(29.8,7.47),(28.7,7.47)]
for j in range(7):
    y=Y+(j-3)*10.1
    band=[(x,Z+z) for x,z in profile]
    obj('SH • crown %02d'%(j+1),[(y-2.74,band),(y+2.74,band)],'Fe',.17,1)
for j in range(6):
    y=Y+(j-2.5)*10.1
    add('SH • recessed return',outline(y,Z,4.22,14.67,.54),30.218,30.35,'Ti',.047)
    if j in (1,4):
        add('SH • copper witness',outline(y,Z,.61,4.93,.2),30.33,30.391,'Gold',.024)
for y in (147.47,224.53):
    add('SH • sunk collar',circle(y,Z,3.77),28.56,29.36,'Black',.069)
    obj('SH • machined bevel',[(x,circle(y,Z,r)) for x,r in [(28.84,3.678),(29.522,3.678),(29.522,3.27),(29.17,2.999),(28.84,2.999)]],'Lip',.046,closed=True)
    obj('SH • inset driver',[(x,circle(y,Z,r,24)) for x,r in [(29.11,2.778),(29.38,2.778),(29.539,2.55),(29.539,1.486),(29.29,1.198),(29.11,1.198)]],'Ti',.054,closed=True)
    add('SH • driver key',circle(y,Z,1.24,6),29.3,29.316,'Black',0.)
P=[];T=[];N=[];UV=[];offset=0
rig=bpy.data.objects['SH_Handguard_Details']
listobs=[o for o in bpy.data.objects if o not in before and o.type=='MESH']
for o in listobs:
    o.data.transform(g.inverted()@Matrix.Scale(.001,4))
    o.data.materials.append(m)
    group=o.vertex_groups.new(name='WPN_root');group.add(list(range(len(o.data.vertices))),1.,'REPLACE')
    for mod in rig.modifiers:
        if mod.type=='ARMATURE':o.modifiers.new('WPN bind','ARMATURE').object=mod.object
    o.data.update()
    v,f=save_surface(o)
    me=o.data;l=np.array([list(tr.loops) for tr in me.loop_triangles])
    n=np.array([tuple(q.vector) for q in me.corner_normals])[l]
    uv=np.array([tuple(q.uv) for q in me.uv_layers[0].data])[l]
    uv[:,:,1]=1.-uv[:,:,1]
    T.append(f+offset);P.append(v);N.append(n);UV.append(uv);offset+=len(v)
p=np.vstack(P);f=np.vstack(T);n=np.vstack(N);uv=np.vstack(UV)
np.savez(work/'rail.npz',p=p,f=f)
with (src/'SH_Rail.bin').open('wb') as h:
    h.write((json.dumps({'vertices':len(p),'triangles':len(f),'uv_sets':1,'bone':'WPN_root'})+'\n').encode())
    (p*[.1,-.1,.1]).astype('f').tofile(h);f.astype('i').tofile(h);(n*[1,-1,1]).astype('f').tofile(h);uv.astype('f').tofile(h)
bpy.ops.wm.save_as_mainfile(filepath=str(src/'HK416_SH_Rail.blend'),relative_remap=True,compress=True)
print('SH RAIL',len(listobs),len(f),m.name,flush=True)
