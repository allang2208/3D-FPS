"""Produce a new geometric FBX and complete editable action/shape key streams using isolated author sources only."""
import bpy,sys,os,json,struct,array,hashlib,gzip,math
from pathlib import Path
from mathutils import Matrix,Quaternion,Vector
def check(ok,n):
    if not ok:raise RuntimeError(str(n))
def hash0(b):return hashlib.sha256(b).hexdigest()
def fp(o):return hash0(json.dumps(o,sort_keys=True,separators=(',',':')).encode())
def read(p):return json.loads(p.read_bytes())
def hammer(root,out):
    # The finalized V8 native motion and bind table, not the obsolete V7 backup,
    # are the authority. Rebuild the Blender-space action from all native keyframes.
    d=read(root/'Data/motion.json')
    parents=read(root/'Data/native-author-inputs.json')['parents']
    sc=bpy.context.scene;r=bpy.data.objects['SK_RusticPickaxe_Rig']
    sc.frame_set(0);old=r.animation_data.action
    check(old.name.startswith('A_Warhammer_QuickReferenceV8') and d['fps']==120 and len(d['frames'])==157,old.name)
    idx=[b.name for b in r.pose.bones]
    rest={b.name:b.matrix_local.copy() for b in r.data.bones}
    local={b.name:rest[b.parent.name].inverted()@rest[b.name] if b.parent else rest[b.name] for b in r.data.bones}
    samples={i:None for i in (0,18,28,34,96,156)}
    for i in samples:
        sc.frame_set(i);samples[i]={b.name:b.matrix.copy()for b in r.pose.bones}
    C=Matrix.Diagonal(Vector((1,-1,1)))
    def build(frame):
        native={}
        def solve(name):
            if name in native:return native[name]
            data=frame[name];p=parents[name]
            a=Matrix.LocRotScale(Vector(data['p']),Quaternion(data['q']),Vector(data['s']))
            native[name]=solve(p)@a if p else a
            return native[name]
        world={}
        for n in idx:
            v=solve(n.lower())
            world[n]=Matrix.LocRotScale(C@v.translation*.01,(C@v.to_quaternion().to_matrix()@C).to_quaternion(),v.to_scale())
        return world
    idle=build(d['frames'][0])
    adjust={n:idle[n].inverted()@samples[0][n] for n in idx}
    action=bpy.data.actions.new('A_Warhammer_QuickReferenceV8_Rebake')
    r.animation_data.action=action;previous={}
    for i,frame in enumerate(d['frames']):
        native=build(frame);pose={n:native[n]@adjust[n] for n in idx}
        for b in r.pose.bones:
            p=pose[b.parent.name] if b.parent else Matrix.Identity(4)
            b.rotation_mode='QUATERNION';b.matrix_basis=local[b.name].inverted()@p.inverted()@pose[b.name]
            q=b.rotation_quaternion.copy()
            if b.name in previous and q.dot(previous[b.name])<0:q.negate()
            previous[b.name]=q.copy();b.rotation_quaternion=q
            for prop in ('location','rotation_quaternion','scale'):b.keyframe_insert(prop,frame=i,group=b.name)
    error=0.
    for i,pose in samples.items():
        sc.frame_set(i);bpy.context.view_layer.update()
        error=max(error,max(abs(pose[n][x][y]-r.pose.bones[n].matrix[x][y])for n in idx for x in range(3)for y in range(4)))
    print('V8 markers',len(samples),'max matrix error',error,flush=True)
    check(error<0.001,'V8 discrepancy '+str(error))
    check(list(action.frame_range)==[0,156],'V8 range')
    sc.frame_set(0)
    return dict(frames=len(d['frames']),rebaked_bones=len(idx),markers=list(samples),error=error)
def produce(root,out,m):
    prefs=bpy.context.preferences.filepaths;prefs.save_version=0;prefs.use_auto_save_temporary_files=False
    answer={}
    for title,job in m['jobs'].items():
        f=root/job['input'];print('SOURCE',title,flush=True)
        check('FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(f),load_ui=False,use_scripts=False),title)
        d=bpy.data
        for lib in d.libraries:
            path=Path(bpy.path.abspath(lib.filepath,library=lib.parent)).resolve(strict=True)
            check(path.is_relative_to(root) and path.relative_to(root).as_posix()in m['sources'] and not lib.is_missing,lib.filepath)
        images={}
        for a in d.images:
            if a.source!='FILE' or a.type in ('RENDER_RESULT','COMPOSITING'):continue
            if not a.packed_file:
                if not a.filepath:continue
                im=Path(bpy.path.abspath(a.filepath,library=a.library)).resolve(strict=True)
                check(im.is_relative_to(root) and im.relative_to(root).as_posix()in m['sources'],im)
            check(min(a.size)>0,a.name)
            images[a.name]=[list(a.size),a.colorspace_settings.name]
        check(not any(x.is_missing for x in d.objects),title)
        extra={}
        if m['group']=='Hammer':extra=hammer(root,out)
        if 'Standard_R13' in title:
            clips=read(root/'Data/Timeline.json')
            check(len(clips)>0 and all(n['end']-n['start']+1==n['samples']for n in clips),title)
            extra['clips']=[(i['key'],i['start'],i['end'])for i in clips]
        objs=[q for q in bpy.context.scene.objects if q.type=='MESH']
        check(len(objs)>0,title)
        sig={}
        for o in objs:
            me=o.data
            pts=array.array('f',[0])*(3*len(me.vertices));me.vertices.foreach_get('co',pts)
            sig[o.name]=[len(me.vertices),len(me.polygons),hash0(pts),[q.name for q in me.uv_layers],[s.material.name if s.material else None for s in o.material_slots]]
        # Keep every FCurve at source resolution, including both handles, slot and interpolation.
        records=[];h=hashlib.sha256()
        with gzip.open(out/(title+'.tracks.gz'),'wb',compresslevel=1)as z:
            for a in sorted(d.actions,key=lambda x:x.name):
                nc=0
                for layer in a.layers:
                    for strip in layer.strips:
                        for bag in getattr(strip,'channelbags',[]):
                            for fc in bag.fcurves:
                                pts=fc.keyframe_points;data=array.array('f',[0])*(2*len(pts));nc+=1
                                head=json.dumps([a.name,layer.name,bag.slot_handle,fc.data_path,fc.array_index,len(pts),[k.interpolation for k in pts]],separators=(',',':')).encode()+b'\n'
                                h.update(head);z.write(head)
                                for k in ('co','handle_left','handle_right'):
                                    if pts:pts.foreach_get(k,data)
                                    h.update(data);z.write(data)
                records.append((a.name,nc,list(a.frame_range)))
        with gzip.open(out/(title+'.tracks.gz'),'rb') as z:check(hashlib.file_digest(z,'sha256').digest()==h.digest(),title)
        # Geometry and motion have separate files; FBX does not bake a subset of the action tracks.
        dest=out/(title+'.fbx')
        check('FINISHED'in bpy.ops.export_scene.fbx(filepath=str(dest),use_selection=False,object_types={'MESH','ARMATURE','EMPTY'},bake_anim=False,
            use_mesh_modifiers=False,add_leaf_bones=False,apply_unit_scale=True,path_mode='STRIP',embed_textures=False),title)
        with dest.open('rb')as hfb:check(hfb.read(18)==b'Kaydara FBX Binary' and dest.stat().st_size>2048,title)
        filedata=dict(objects=sig,bones={a.name:[b.name for b in a.bones]for a in d.armatures},images=images,actions=records,channels=h.hexdigest(),**extra)
        (out/(title+'.json')).write_text(json.dumps(filedata,ensure_ascii=False),encoding='utf8')
        answer[title]=dict(meshes=len(sig),vertices=sum(v[0]for v in sig.values()),images=len(images),actions=len(records),signature=fp(filedata),**extra)
        print('GENERATED',title,len(sig),len(records),flush=True)
    return answer
