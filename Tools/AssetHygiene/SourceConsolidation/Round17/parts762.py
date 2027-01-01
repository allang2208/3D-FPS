"""Author all 31 post-bake streams from the current editable scenes. Never import historical FBXs."""
from pathlib import Path
import bpy,numpy as np,sys,json,hashlib,ast,math,os,array
base=Path(sys.argv[-1]).resolve(strict=True)
spec=json.loads((base/'job.json').read_bytes());out=base/'Parts';out.mkdir()
seen=set();bad=[]
def require(ok,msg):
    if not ok:raise RuntimeError(str(msg))
def guard(event,args):
    if event in ('subprocess.Popen','os.system','socket.connect'):raise RuntimeError(event)
    if event!='open'or not isinstance(args[0],(str,bytes)):return
    p=os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
    if p.startswith(os.path.normcase(str(base))+'\\'):
        seen.add(os.path.relpath(p,base).replace('\\','/'));return
    if p.startswith(('d:\\','f:\\','y:\\','\\\\')):bad.append(p);raise RuntimeError(p)
sys.addaudithook(guard)
for n,h in spec['inputs'].items():
    p=base/n
    with p.open('rb')as f:require(hashlib.file_digest(f,'sha256').hexdigest()==h,n)
FRAMES=json.loads((base/spec['frames']).read_bytes())
ROOT_REST=np.asarray(FRAMES['root_rest'],dtype='f8')
FLIP=np.array([.01,-.01,.01],dtype='f8')
EXP_DIR=out
def func(key,name):
    p=base/spec['builders'][key]
    node,=[n for n in ast.parse(p.read_text(encoding='utf-8-sig')).body if isinstance(n,ast.FunctionDef)and n.name==name]
    env=dict(globals());exec(compile(ast.Module(body=[node],type_ignores=[]),str(p),'exec'),env);return env[name]
def open_scene(role):
    require('FINISHED'in bpy.ops.wm.open_mainfile(filepath=str(base/spec['scenes'][role]),load_ui=False,use_scripts=False),role)
    require(not bpy.data.libraries and not any(x.filepath and x.source=='FILE'and not x.packed_file for x in bpy.data.images),role)
def rifle(role):
    open_scene(role)
    export=func('Factory' if role=='Sights'else role,'export_ue_bin')
    for name in spec['groups'][role]:
        ob=bpy.data.objects.get(name)
        if role=='EmRail'and name in ('A762EM_Handguard_root','A762EM_Copper_root'):
            me=bpy.data.objects['A762EM_Handguard_root'].data;me.calc_loop_triangles()
            x=np.empty(len(me.loops),dtype='f4');me.attributes['part_id'].data.foreach_get('value',x)
            is_copper=np.rint(x[[f.loops[0]for f in me.loop_triangles]]*255)==190
            copper=name=='A762EM_Copper_root'
            func('Copper','export_filtered_bin')(me,is_copper if copper else ~is_copper,name,'M_A762_EMRail_Copper'if copper else 'M_A762_Handguard')
        elif role=='Sights':export(ob,is_body=False,out_name=name+'.bin')
        else:export(ob)
def magazines():
    open_scene('Magazines')
    export=func('Magazines','export_ue_bin')
    groups={}
    for ob in bpy.context.scene.objects:
        asset=ob.get('mag_asset')
        if asset=='WorkbenchMag':export(ob,out/'SM_GA_a762_magazine_V2.bin');continue
        require(asset in ('ExtMag','Drum'),ob.name)
        pid=round(ob.data.color_attributes['PartID'].data[0].color[0]*255)
        group='Polymer' if pid in (70,85,140,145)else 'Metal' if asset=='ExtMag'else 'Steel'
        if asset=='ExtMag':
            group='Polymer' if ob.name.startswith(('V2_ExtMag_Body','V2_ExtMag_Bumper','V2_ExtMag_WinBacking','V2_ExtMag_HRib','V2_ExtMag_VRib','V2_ExtMag_Stipple'))else 'Metal'
        groups.setdefault(asset+'_'+group,[]).append(ob)
    for key,parts in groups.items():
        bpy.ops.object.select_all(action='DESELECT')
        for ob in parts:ob.select_set(True)
        bpy.context.view_layer.objects.active=parts[0]
        bpy.ops.object.join();ob=bpy.context.view_layer.objects.active
        ob.name='M_'+key
        bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(60),island_margin=.008,area_weight=0.,correct_aspect=True,scale_to_bounds=False)
        bpy.ops.object.mode_set(mode='OBJECT')
        export(ob,out/('SM_A762_'+key+'_V2.bin'))
for name in ('Factory','Sights','EmRail','Amethyst'):rifle(name)
magazines()
require(not bad,bad)
with (base/'reads.json').open('x')as f:json.dump(dict(seen=sorted(seen),bad=bad),f)
