"""Blender authoring worker. Only operates on plain relative, declared files in a private checkout."""
from pathlib import Path
import json,sys,hashlib,os,runpy,ast,math,struct,collections
import bpy,numpy as np
base=Path(sys.argv[-1]).resolve(strict=True)
sys.dont_write_bytecode=True
bpy.context.preferences.filepaths.save_version=0
bpy.context.preferences.filepaths.use_auto_save_temporary_files=False
out=base/'Output';out.mkdir();seen=set();bad=[]
def need(v,reason):
    if not v:raise RuntimeError(str(reason))
def audit(e,a):
    if e in ('socket.connect','subprocess.Popen','os.system'):raise RuntimeError(e)
    if e!='open'or not isinstance(a[0],(bytes,str)):return
    p=os.path.normcase(os.path.abspath(os.fsdecode(a[0])))
    if p.startswith(os.path.normcase(str(base))+'\\'):
        seen.add(os.path.relpath(p,base).replace('\\','/'));return
    if p.startswith(('d:\\','f:\\','y:\\','\\\\')):
        bad.append(p);raise RuntimeError('external input '+p)
sys.addaudithook(audit)
def read(p):return json.loads(p.read_bytes())
def store(p,v):
    with p.open('x',encoding='utf8')as f:json.dump(v,f,ensure_ascii=False,sort_keys=True)
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
plan=read(base/'source.json')
for n,h in plan['inputs'].items():
    p=base/n;need(p.resolve(strict=True)==p and p.is_relative_to(base) and sha(p)==h,n)
def links():
    def check(s):
        p=Path(s).resolve(strict=True)
        need(p.is_relative_to(base) and p.relative_to(base).as_posix()in plan['inputs'],p)
    for lib in bpy.data.libraries:
        need(not lib.is_missing,lib.name)
        check(bpy.path.abspath(lib.filepath,library=lib.parent))
    for im in bpy.data.images:
        if im.source!='FILE'or im.type in ('RENDER_RESULT','COMPOSITING')or im.packed_file:continue
        if im.filepath:check(bpy.path.abspath(im.filepath,library=im.library))
    need(not any(v.is_missing for v in bpy.data.objects),'missing linked object')
def inventory():
    result={}
    for ob in bpy.context.scene.objects:
        if ob.type!='MESH':continue
        me=ob.data;h=hashlib.sha256()
        for part,field,n,typ in [(me.vertices,'co',3,'<f4'),(me.loops,'vertex_index',1,'<i4'),(me.polygons,'material_index',1,'<i4')]:
            a=np.empty(len(part)*n,dtype=typ);part.foreach_get(field,a);h.update(a.tobytes())
        for layer in me.uv_layers:
            a=np.empty(2*len(layer.data),dtype='<f4');layer.data.foreach_get('uv',a);h.update(a.tobytes())
        result[ob.name]=[len(me.vertices),len(me.polygons),[s.name if s else ''for s in me.materials],h.hexdigest()]
    return result
def select(items):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in items:
        ob.hide_viewport=False;ob.hide_set(False);ob.select_set(True)
    bpy.context.view_layer.objects.active=items[0]
def export_model(name):
    objects=[o for o in bpy.context.scene.objects if o.type in ('MESH','ARMATURE')and o.name in bpy.context.view_layer.objects and not o.hide_render]
    if not any(o.type=='MESH' for o in objects):objects=[o for o in bpy.context.view_layer.objects if o.type in ('MESH','ARMATURE')]
    need(objects,name);select(objects)
    path=out/(name+'.fbx')
    need('FINISHED' in bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'ARMATURE','MESH'},bake_anim=False,axis_forward='-Y',axis_up='Z',use_mesh_modifiers=True,mesh_smooth_type='FACE',add_leaf_bones=False),name)
    return len(objects)
report={}
for name,q in sorted(plan['masters'].items()):
    source=base/q['source']
    need('FINISHED'in bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False),name)
    links();data=inventory();need(data,name)
    detail=report[name]={'meshes':data,'actions':len(bpy.data.actions)}
    if name=='ReferenceGrip':
        need(all(o.type=='MESH'for o in bpy.context.selected_objects),name)
        grip=bpy.data.objects['AKM_Resonance_ExistingGraspFrame']
        need(grip==bpy.context.view_layer.objects.active and grip.select_get(),name)
        bpy.ops.object.join()
        grip.name='SM_AKM_angled'
        tri=grip.modifiers.new('Export triangles','TRIANGULATE')
        tri.keep_custom_normals=True
        bpy.ops.object.modifier_apply(modifier=tri.name)
        need('FINISHED'in bpy.ops.export_scene.fbx(filepath=str(out/(grip.name+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE',use_tspace=False,path_mode='STRIP'),name)
    elif name=='HRX':
        ob=bpy.data.objects['SM_HRX8M_'+plan['gun']+'_LOD0'];select([ob])
        need('FINISHED'in bpy.ops.export_scene.fbx(filepath=str(out/(ob.name+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',add_leaf_bones=False,bake_anim=False,mesh_smooth_type='FACE',use_tspace=True,path_mode='RELATIVE',embed_textures=False),name)
    elif name=='Aegis':
        script=base/plan['aegis'];s=script.read_text(encoding='utf-8-sig')
        node=next(v for v in ast.parse(s).body if isinstance(v,ast.FunctionDef)and v.name=='export_4lods_fbx')
        env=dict(scene=bpy.context.scene,FBX_DIR=out,bpy=bpy,np=np,math=math)
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(script),'exec'),env)
        ob=bpy.data.objects['SM_AKM_BlackFalcon_Exterior']
        lods=env['export_4lods_fbx'](ob,ob.name)
        detail['lods']=[{k:v for k,v in r.items()if k!='fbx'}for r in lods]
    elif name=='Magazine':
        p=base/plan['magazine'];o=bpy.data.objects['SM_ExtMag_AKM40_Continuous']
        select([o]);runpy.run_path(str(p))['export'](o.data,out/(o.name+'.fbx'))
    elif name=='GripReference':
        s=bpy.context.scene;r=bpy.data.objects['SK_M4_Infima'];a=bpy.data.actions[source.stem]
        r.animation_data.action=a;r.animation_data.action_slot=a.slots[0];s.frame_set(0);select([r])
        need('FINISHED'in bpy.ops.export_scene.fbx(filepath=str(out/(source.stem+'.fbx')),use_selection=True,object_types={'ARMATURE'},axis_forward='-Y',axis_up='Z',add_leaf_bones=False,bake_anim=True,bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,bake_anim_force_startend_keying=True,bake_anim_step=1,bake_anim_simplify_factor=0),name)
        detail['frames']=list(a.frame_range)
    elif name in ('ForeEnd','AegisEditable'):
        detail['source_objects']=len(data)
    else:
        detail['exported']=export_model(name)
    print('BUILT',name,len(data),flush=True)
need(not bad,bad)
store(base/'report.json',report);store(base/'reads.json',dict(seen=sorted(seen),denied=bad))
print('AUTHOR_COMPLETE',flush=True)
