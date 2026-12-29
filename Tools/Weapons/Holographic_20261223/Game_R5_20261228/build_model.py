"""Build HX10 R5 from the player's approved R4 profile. No UE state or reticle is baked here."""
from pathlib import Path
import bpy,bmesh,numpy as np,sys,os,json
from mathutils import Matrix,Vector
here=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(here.parent/'Model_R2'))
from hx_tangents import new_mesh
root=here.parents[3];job=root/'Work/HX10_Stepped_20261228'
art=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))
family=art/'Holographic_20261223'
src=job/'Inputs';frames=json.loads((src/'frames.json').read_text())
plans=json.loads((job/'plan.json').read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene;sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=1;sc.unit_settings.length_unit='MILLIMETERS'
matnames=['M_HX10_Housing_4K','M_HX10_Controls_4K','M_HX10_Lens_AR','M_HX10_Reticle']
with bpy.data.libraries.load(str(family/'Model_R2/HX10_Master.blend'),link=False) as (a,b):
    b.materials=list(matnames)
mats=[bpy.data.materials[k] for k in matnames]
for img in bpy.data.images:
    texture=family/'Model_R2/Textures'/img.name
    if texture.is_file():img.filepath=str(texture)
with bpy.data.libraries.load(str(family/'CAD_R4_20261228/HX10_R4_Study.blend'),link=False) as (a,b):
    b.objects=[k for k in a.objects if k.startswith('R4.')]
parts=list(b.objects)
for ob in parts:sc.collection.objects.link(ob)
bpy.context.view_layer.update()
def vals(mesh,attr,field,n,kind='f'):
    seq=getattr(mesh,attr);v=np.empty((len(seq),n),kind)
    seq.foreach_get(field,v.ravel());return v
# Coordinates on the machine-finish pads of the shipped Housing atlas. Keep the four original draw slots.
def planar(p,f,tone):
    q=p[f];fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])
    axis=np.argmax(abs(fn),axis=1);uv=np.empty(q.shape[:2]+(2,),float)
    for d in range(3):
        take=axis==d
        uv[take]=q[take][:,:,[i for i in range(3) if i!=d]]
    # The 4K housing reserves the top 240 rows for the original adapter and wrap.
    if tone=='frame':
        uv[:,:,0]=.47+uv[:,:,0]*.0061
        for d in range(3):
            take=axis==d
            v=q[take,:,2 if d!=2 else 1]
            uv[take,:,1]=.964+v*.00093
    else:
        a,b,scale={'dark':(3238,1479,2.06),'light':(1928,2840,2.12),'edge':(1961,2549,.68),'satin':(367,2891,4.1)}[tone]
        uv=(uv*scale+np.array([a,b]))/4096.
    return uv.astype('f')
def pack(ob,tone,lod):
    for mod in ob.modifiers:
        if mod.type=='BEVEL':mod.segments=[2,1,1][lod]
    dg=bpy.context.evaluated_depsgraph_get();o=ob.evaluated_get(dg)
    me=o.to_mesh()
    me.calc_loop_triangles()
    p=vals(me,'vertices','co',3)
    f=vals(me,'loop_triangles','vertices',3,'i')
    loops=vals(me,'loop_triangles','loops',3,'i')
    n=vals(me,'corner_normals','vector',3)[loops]
    o.to_mesh_clear()
    q=p[f];use=np.linalg.norm(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]),axis=1)>1.e-5
    f=f[use];n=n[use]
    return p,f,n,planar(p,f,tone),np.zeros(len(f),'i')
def rail_piece(title,path,ya,yb,r,lod,tone):
    n=len(path);points=[(x,y,z) for y in [ya,yb] for x,z in path]
    faces=[list(range(n)),list(reversed(range(n,n*2)))]+[[i,(i+1)%n,(i+1)%n+n,i+n] for i in range(n)]
    me=bpy.data.meshes.new(title);me.from_pydata(points,[],faces);me.update()
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
    ob=bpy.data.objects.new(title,me);sc.collection.objects.link(ob)
    if r:
        bevel=ob.modifiers.new('Edge','BEVEL');bevel.width=r;bevel.segments=2;bevel.harden_normals=True
        ob.modifiers.new('Planar','WEIGHTED_NORMAL')
    result=pack(ob,tone,lod)
    bpy.data.objects.remove(ob,do_unlink=True);bpy.data.meshes.remove(me)
    return result
def get_npz(file):
    with np.load(src/(file+'.npz')) as data:return tuple(data[k].copy() for k in ['p','f','n','uv','s'])
def merge(rows):
    offset=0;faces=[]
    for p,f,n,uv,s in rows:
        faces.append(f+offset);offset+=len(p)
    return [np.concatenate(faces) if i==1 else np.concatenate([row[i] for row in rows]) for i in range(5)]
def r4part(ob,lod):
    if lod==2 and any(k in ob.name for k in ('toe texture','Heel grip','Rake ','Heel insert')):return None
    tone='frame'
    if 'reveal' in ob.name or 'Heel insert' in ob.name:tone='dark'
    if 'Relief' in ob.name or 'Rake ' in ob.name or 'grip' in ob.name or 'texture' in ob.name:tone='light'
    if 'continuous' in ob.name:tone='satin'
    return pack(ob,tone,lod)
from functools import lru_cache
wall_z={ob.name:[v.co.copy() for v in ob.data.vertices] for ob in parts if 'Stepped sidewall' in ob.name}
@lru_cache(None)
def skirt(lod,depth,width,high):
    # Form the return out of the same side wall. The rail interface stays
    # behind the outer face, with no separate line across the toe or heel.
    result=[]
    for ob in parts:
        if 'continuous lower deck' in ob.name:continue
        wall='Stepped sidewall' in ob.name
        if wall:
            for v,origin in zip(ob.data.vertices,wall_z[ob.name]):
                v.co=origin
                if abs(origin.y)<17:v.co.y=np.sign(origin.y)*width
                if origin.z<4.0:
                    v.co.z=(-depth if origin.z<1.1 else -depth+2.35)
                elif high and origin.x<-44:
                    # Raise the toe of the high-rail wall before the bevel pass.
                    v.co.z=12.5 if origin.x<-63.9 else 13.22
            ob.data.update()
        part=r4part(ob,lod)
        if part is not None:result.append(part)
    return merge(result)
def panels(design,lod):
    # A full-length return encloses the old side opening. The relief is cut around
    # each actual receiver, never represented by a visible row of individual jaws.
    front=design['front'];h=design['seat']
    # Each receiver has a different rail crown. Cut the cavity in the inside
    # face only, preserving the four stock sockets and the zero-tunnel frame.
    bottom=[(front,h+.48),(front+.92,h)]
    if 'toe' in design:
        x,z=design['toe']
        bottom=[(front,z+.5),(front+.92,z),(x-1,z),(x,h)]
    heel=h
    if 'heel' in design:
        x,heel=design['heel']
        bottom.extend([(x-1,h),(x,heel)])
    bottom.extend([(47.25,heel),(48.3,heel+1.)])
    base=bottom+[(48.3,12.6),(47,14.2),(-30,14.2),(-38.5,16.4),(-42,15.7),
                 (-42+(front+42)*.165,12.95 if h>10 else 12.),
                 (front+min(2.2,(-42-front)*.15),12.95 if h>10 else 12.),(front,12.55 if h>10 else 9.8)]
    width=design['wall']+.49
    out=[rail_piece('Saddle',base,-width,width,.26 if lod==0 else .135,lod,'satin')]
    if design.get('carry'):
        # The channel floor is flat. The two lips rise towards the shooter.
        bottom=-design.get('channel_depth',20.06)
        out.append(rail_piece('Carry channel', [(-56,-18.4),(-53.5,bottom),(42,bottom),(45.5,-18.1),(45.5,1),(-56,1)],-6.7,6.7,.28,lod,'dark'))
        out.append(rail_piece('Carry spine', [(-57,-17.85),(46.3,-9.28),(46.3,1.1),(-57,1.1)],-13.36,13.36,.23,lod,'satin'))
        for sign in (-1,1):
            out.append(rail_piece('Carry return',[(-57,-17.2),(-55.7,-18.61),(45.2,-10.24),(46.3,-9.13),(46.3,1),(-57,1)],13.04*sign,14.2*sign,.2,lod,'frame'))
            out.append(rail_piece('Carry lower bevel',[(-50,-12),(-49,-13.15),(28,-6.9),(-48,-6.9)],14.12*sign,14.44*sign,.115,lod,'dark'))
    if 'foot' in design:
        a,b,d,inner,outer=design['foot']
        arc=design['insole']
        foot=[(x,y) for x,y in arc]+[(b,3.1),(a,3.1)]
        out.append(rail_piece('Slide saddle',foot,-inner-.05,inner+.05,.065,lod,'dark'))
        walls=[(a-.2,-.45),(a+1.25,-d+.8),(a+2.3,-d),(b-1.9,-d),(b,-d+1.9),(b+.3,-.45),(b+.3,1),(a-.2,1)]
        for sign in (-1,1):
            out.append(rail_piece('Slide guard',walls,sign*inner,sign*outer,.14,lod,'satin'))
    for item in design.get('covers',[]):
        a,b,depth,inset,outset=item[:5]
        z=item[5] if len(item)>5 else 1.1
        edge=min(.85,depth*.23,(b-a)*.13)
        profile=[(a,.1),(a+edge,-depth+edge),(a+2*edge,-depth),(b-2*edge,-depth),(b-edge,-depth+edge),(b,.1),(b,z),(a,z)]
        for side in (-1,1):
            out.append(rail_piece('Flush cheek',profile,side*inset,side*outset,.16 if lod<2 else .07,lod,'dark'))
    for block in design.get('pads',[]):
        a,b,za,zb,y0,y1=block
        out.append(rail_piece('Hidden sole',[(a,za),(b,za),(b,zb),(a,zb)],y0,y1,.12 if lod<2 else 0,lod,'frame'))
    return out
def assemble(key,design,j):
    spec=frames[design['source']]
    upper=get_npz('upper'+str(j))
    R=np.array(spec['R']);scale=spec['scale'];T=np.array(spec['T'])
    if 'z' in design:T[2]+=design['z']*scale
    cells=[upper]
    if design['source'] in ('G18','M1911','PitViper2011','DanWesson715'):
        p,f,n,uv,s=upper
        ids=np.unique(f[s==3]);center=np.array([6.53782,0,51.75324])
        rs=1.15 if design['source']=='DanWesson715' else 1.18
        p[ids]=center+(p[ids]-center)*[1,rs,rs]
    shell=[a.copy() for a in skirt(j,design['skirt'],design['wall'],design['seat']>10)]
    if 'front' in design:
        # Keep the step and its rear tangent. Only shorten the forward ledge on a short bridge.
        x=shell[0][:,0];x[:]=np.interp(x,[-65,-42,60],[design['front'],-42,60])
    if design['seat']>10:
        p=shell[0]
        inner=(abs(p[:,1])<19.4)&(p[:,2]<11.76)
        p[inner,2]=11.68+.12*(p[inner,2]-11.2)
        p[(p[:,0]<-45)&(abs(p[:,1])<15.),2]+=1.
    cells.append(shell)
    cells.extend(panels(design,j))
    p,f,n,uv,s=merge(cells)
    p=p@R.T*scale+T
    n=n@R.T
    if spec['has_bespoke_adapter'] and not design.get('skip_adapter'):
        adapter=get_npz(design['source']+str(j))
        if design.get('trim'):
            # The old pistol adapter had several towers hidden inside the short base.
            # Preserve its receiver end and retract the towers inside the new seat.
            q=(adapter[0]-T)@R/scale
            above=q[:,2]>0
            q[above,2]*=.015
            adapter[0][:]=q@R.T*scale+T
        p,f,n,uv,s=merge([(p,f,n,uv,s),adapter])
    return p,f,n,uv,s
def export(key,design):
    spec=frames[design['source']];col=bpy.data.collections.new(key);sc.collection.children.link(col)
    rows=[];sockets=spec['sockets_ue_cm']
    folder=job/'FBX'/key;folder.mkdir(exist_ok=True,parents=True)
    for j in range(3):
        p,f,n,uv,s=assemble(key,design,j)
        if not j:
            np.savez_compressed(job/'FBX'/key/'review.npz',p=p.astype('f'),f=f.astype('i'),s=s)
        name='SM_HX10_'+key+'_LOD'+str(j)
        rt=p[np.unique(f[s==3])].mean(0)
        aim=np.array(sockets['AimCenter'])*[10,-10,10]
        front=np.array(sockets['SightFront'])*[10,-10,10]
        direction=(aim-front)/np.linalg.norm(aim-front)
        if np.linalg.norm(rt-aim)>.01 or np.mean(n[s==3]@direction)<.999:raise ValueError((key,rt,aim))
        me=new_mesh(name,p*.001,f,n,uv,s)
        for m in mats:me.materials.append(m)
        obj=bpy.data.objects.new(name,me);col.objects.link(obj)
        bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
        if not j:
            for tag,pos in sockets.items():
                marker=bpy.data.objects.new(key+'__'+tag,None);col.objects.link(marker);marker.parent=obj
                marker.location=Vector(pos)*.01;marker.location.y*=-1;marker.empty_display_size=.003
        fn=folder/(name+'.fbx')
        if not (job/'Initial/manifest.json').exists() or not fn.exists() or design['source']=='M16A2':
            bpy.ops.export_scene.fbx(filepath=str(fn),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',bake_anim=False,add_leaf_bones=False,mesh_smooth_type='FACE',use_tspace=True,path_mode='STRIP')
        rows.append(dict(file=fn.relative_to(job).as_posix(),triangles=len(f),err_mm=float(np.linalg.norm(rt-aim)),facing=float(np.mean(n[s==3]@direction))))
        if j:obj.hide_render=True;obj.hide_set(True)
    col.hide_render=col.hide_viewport=key!='Picatinny_R5'
    return dict(files=rows,sockets_ue_cm=sockets,**design)
man={}
for key,design in plans.items():
    man[key]=export(key,design)
    print('HX5',key,[q['triangles'] for q in man[key]['files']],flush=True)
(job/'manifest.json').write_text(json.dumps(man,indent=2))
for ob in parts:bpy.data.objects.remove(ob,do_unlink=True)
bpy.ops.wm.save_as_mainfile(filepath=str(job/'HX10_R5_Fitted.blend'),compress=True,relative_remap=False)
