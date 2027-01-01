"""Blender 5.1 only. Read-only cold open in an isolated copy; no external auto-execution."""
from pathlib import Path
import sys,json,hashlib,bpy,os,ctypes,struct
root=Path(sys.argv[sys.argv.index('--')+1]).resolve(strict=True)
mode=sys.argv[sys.argv.index('--')+2]
out=root/(mode+'.jsonl')
packs=root/(sys.argv[sys.argv.index('--')+3]+'Check')/'SourceAssets'
base=root/mode/'SourceAssets'
index,=(packs/'ProductionMasters_20261228'/'Editions').glob('*.json')
plan=json.loads(index.read_bytes())
ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x40)
bpy.context.preferences.filepaths.save_version=0
bpy.context.preferences.filepaths.use_auto_save_temporary_files=False
def ck(x,s):
    if not x:raise ValueError(s)
def fp(v):return hashlib.sha256(json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def mat(m):return [[round(q,7) for q in row] for row in m]
def inspect(rel,spec):
    path=base/rel
    ck(path.is_file() and path.resolve()==path and path.is_relative_to(base),rel)
    ck('FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False),rel)
    d=bpy.data
    ck(len(d.libraries)==1,rel+' library count')
    libraries=[]
    for lib in d.libraries:
        loc=Path(bpy.path.abspath(lib.filepath,library=lib.parent)).resolve()
        ck(loc.is_file() and loc.is_relative_to(base) and not lib.is_missing,rel+' unresolved library '+str(loc))
        dep=loc.relative_to(base).as_posix()
        ck(dep in spec['dependencies'],dep)
        libraries.append(dep)
    ck(not any(getattr(obj,'is_missing',False) for obj in d.objects),rel+' missing object')
    images={};packed=0;external=0
    for a in d.images:
        if a.source!='FILE' or a.type in ('RENDER_RESULT','COMPOSITING'):continue
        if a.packed_file:packed+=1
        elif a.filepath:
            p=Path(bpy.path.abspath(a.filepath,library=a.library)).resolve()
            ck(p.is_relative_to(base) and p.is_file(),[a.name,str(p)])
            external+=1
        else:continue
        size=tuple(a.size)
        ck(min(size)>0,[a.name,a.filepath,'cannot decode'])
        images[a.name]=(size,a.colorspace_settings.name,a.alpha_mode,a.source)
    for a in d.sounds:
        if not a.packed_file and a.filepath:
            p=Path(bpy.path.abspath(a.filepath,library=a.library)).resolve()
            ck(p.is_relative_to(base) and p.is_file(),p)
    for a in d.fonts:
        if not a.packed_file and a.filepath and a.filepath!='<builtin>':
            p=Path(bpy.path.abspath(a.filepath,library=a.library)).resolve()
            ck(p.is_relative_to(base) and p.is_file(),p)
    actions={}
    slots={}
    for a in d.actions:
        curves=[]
        for layer in a.layers:
            for strip in layer.strips:
                for bag in getattr(strip,'channelbags',[]):
                    for c in bag.fcurves:
                        pts=c.keyframe_points
                        import array
                        buf=array.array('f',[0])*(len(pts)*2)
                        if pts:pts.foreach_get('co',buf)
                        keys=hashlib.sha256(buf)
                        for handle in ('handle_left','handle_right'):
                            if pts:pts.foreach_get(handle,buf)
                            keys.update(buf)
                        curves.append((c.data_path,c.array_index,len(pts),keys.hexdigest()))
        actions[a.name]=(list(a.frame_range),[s.identifier for s in a.slots],sorted(curves))
    ck(not any('AKM' in a.upper() or 'SVD' in a.upper() for a in actions),rel+' other weapon action')
    ck(any('A762' in a.upper() for a in actions),rel+' missing A762')
    for o in d.objects:
        a=o.animation_data
        if a and a.action:slots[o.name]=(a.action.name,getattr(a.action_slot,'identifier',''))
    fonts=sorted((a.name,bool(a.packed_file)) for a in d.fonts)
    for actor in d.objects:
        if actor.type=='ARMATURE' and actor.pose:
            ck(all(b.bone is not None for b in actor.pose.bones),actor.name)
    objects=[(o.name,o.type,o.parent.name if o.parent else '',mat(o.matrix_basis),o.hide_render,o.hide_viewport,
              [s.material.name if s.material else '' for s in o.material_slots]) for o in d.objects]
    geometry=[(m.name,len(m.vertices),len(m.polygons),len(m.edges),[a.name for a in m.uv_layers],
        [a.name for a in m.shape_keys.key_blocks] if m.shape_keys else [])for m in d.meshes]
    bones=[(a.name,b.name,b.parent.name if b.parent else '',mat(b.matrix_local))for a in d.armatures for b in a.bones]
    materials=[]
    for m in d.materials:
        tree=m.node_tree
        nodes=sorted((v.name,v.bl_idname,v.image.name if getattr(v,'image',None) else '') for v in tree.nodes) if tree else []
        links=sorted((e.from_node.name,e.from_socket.identifier,e.to_node.name,e.to_socket.identifier)for e in tree.links) if tree else []
        materials.append((m.name,nodes,links))
    sc=[(x.name,x.frame_start,x.frame_end,x.render.fps,x.render.fps_base,x.camera.name if x.camera else '') for x in d.scenes]
    rig=d.objects['SK_M4_Infima']
    scene=bpy.context.scene
    action=rig.animation_data.action
    ck(action and 'A762' in action.name and (scene.render.fps/scene.render.fps_base)==120,rel+' timing')
    samples={};contacts=[]
    if Path(rel).stem.startswith('A_A762'):
        expected='RightChargeNatural' if rel.startswith('A762Right') else 'A762BodySupport'
        ck(action.name.endswith(expected) and list(action.frame_range)==[0,515],action.name)
        for f in (0,120,254,270,315,340,380,402,440,515):
            scene.frame_set(f);bpy.context.view_layer.update()
            samples[f]={n:mat(rig.pose.bones[n].matrix) for n in ('hand_l','hand_r','WPN_root','WPN_SOCKET_Magazine')}
        if rel.endswith('RightCharge20260922/base/A_A762_reload_empty.blend'):
            def seat(f):
                scene.frame_set(f);bpy.context.view_layer.update()
                return rig.pose.bones['WPN_root'].matrix.inverted() @ rig.pose.bones['WPN_SOCKET_Magazine'].matrix
            target=seat(515)
            for f in range(120,271,2):
                m=seat(f)
                contacts.append(dict(frame=f,distance_mm=(m.translation-target.translation).length*1000,
                         angle=m.to_quaternion().rotation_difference(target.to_quaternion()).angle))
    return dict(scene=rel,active=action.name,contacts=contacts,poses=samples,images=len(images),external=external,packed=packed,objects=len(objects),bones=len(bones),meshes=len(geometry),
        action_names=sorted(actions),bindings=slots,libraries=sorted(libraries),actions=len(actions),materials=len(materials),fingerprints={k:fp(v) for k,v in dict(poses=samples,contacts=contacts,images=images,slots=slots,fonts=fonts,libraries=sorted(libraries),objects=sorted(objects),
        geometry=sorted(geometry),bones=sorted(bones),actions=actions,materials=sorted(materials),scenes=sorted(sc)).items()})
with out.open('x',encoding='utf8') as f:
    for rel,entry in plan['sources'].items():
        try:record=inspect(rel,entry)
        except Exception as exc:
            record=dict(scene=rel,error=str(exc));print('HELD',record,flush=True)
        f.write(json.dumps(record,ensure_ascii=False)+'\n');f.flush()
print('ROUND11 FINISHED',mode,len(plan['sources']),flush=True)
