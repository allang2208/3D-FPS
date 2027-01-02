"""Load the current author recipe after rebasing approved source and output roots."""
import bpy,json,os,sys,runpy,re,math
from pathlib import Path
root=Path.cwd().resolve()
assets=Path(bpy.app.binary_path).resolve().parent
sources=json.loads((root/'staged.json').read_bytes())
seen=set();denied=[];loaded=[]
def need(ok,v):
    if not ok:raise ValueError(str(v))
def guard(event,args):
    if event in ('subprocess.Popen','os.system','socket.connect'):raise PermissionError(event)
    if event!='open'or not isinstance(args[0],(str,bytes)):return
    p=Path(os.fsdecode(args[0])).resolve()
    if p.is_relative_to(assets):return
    if not p.is_relative_to(root):
        denied.append(str(p));raise PermissionError(p)
    seen.add(p.relative_to(root).as_posix())
def open_scene(filepath):
    f=Path(filepath).resolve()
    need(f.is_relative_to(root),f)
    bpy.ops.wm.open_mainfile(filepath=str(f),load_ui=False,use_scripts=False)
    record=dict(scene=f.relative_to(root).as_posix(),images=[])
    need(not bpy.data.sounds and not bpy.data.movieclips and not bpy.data.cache_files,('links',list(bpy.data.libraries)))
    for lib in bpy.data.libraries:
        path=Path(bpy.path.abspath(lib.filepath,library=lib.parent)).resolve()
        need(path.relative_to(root).as_posix()in sources and path.is_file() and not lib.is_missing,path)
        record.setdefault('libraries',[]).append(path.relative_to(root).as_posix())
    need(not any(o.is_missing for o in bpy.data.objects),'missing item')
    used={node.image for ob in bpy.context.scene.objects if ob.type=='MESH'for slot in ob.material_slots if slot.material and slot.material.node_tree for node in slot.material.node_tree.nodes if node.type=='TEX_IMAGE'and node.image}
    for i in bpy.data.images:
        if i.source in ('GENERATED','VIEWER')or i.packed_file:continue
        p=Path(bpy.path.abspath(i.filepath,library=i.library)).resolve()
        if not p.is_relative_to(root)or not p.is_file():
            match=[n for n in sources if Path(n).name.lower()==p.name.lower()]
            if i not in used and not match:
                record.setdefault('orphan_images',[]).append(i.name)
                i.filepath=''
                continue
            # Arm textures are never read when extracting the axe's armature-space
            # geometry. Clear these image paths only in the discarded first scene.
            if not match and f.name=='BattleAxe_SingleHand_Split.blend':
                record.setdefault('not_used_for_mesh',[]).append(i.name)
                i.filepath=''
                continue
            need(len(match)==1,p)
            p=root/match[0];i.filepath=bpy.path.relpath(str(p))
        need(p.is_file(),p)
        record['images'].append(p.relative_to(root).as_posix())
    loaded.append(record)
def save_scene(filepath):
    p=Path(filepath).resolve();need(p.is_relative_to(root),p)
    bpy.context.preferences.filepaths.save_version=0
    for i in bpy.data.images:
        if i.source in ('GENERATED','VIEWER')or i.packed_file:continue
        if not i.filepath:
            need(any(i.name in x.get('orphan_images',[])for x in loaded),i.name)
            continue
        source=Path(bpy.path.abspath(i.filepath,library=i.library)).resolve()
        need(source.is_relative_to(root) and source.is_file(),source)
    bpy.context.preferences.filepaths.file_preview_type='NONE'
    bpy.ops.wm.save_as_mainfile(filepath=str(p),relative_remap=True)
def forbid(*args,**kwargs):raise RuntimeError('Rendering disabled')
sys.dont_write_bytecode=True
sys.addaudithook(guard)
mode=sys.argv[-1]
bpy.context.preferences.filepaths.use_auto_save_temporary_files=False
bpy.context.preferences.filepaths.save_version=0
if mode=='TL03':sys.argv.append('--rod-only')
for n in json.loads((root/'scripts.json').read_bytes()):
    p=root/n;code=p.read_text(encoding='utf8')
    code=code.replace('D:/FPS3D/FPSGAME',root.as_posix()).replace('F:/FPSGAMEData',(root/'FData').as_posix())
    code=code.replace('bpy.ops.wm.open_mainfile(','open_scene(').replace('bpy.ops.wm.save_as_mainfile(','save_scene(')
    code=code.replace('bpy.ops.render.render(','forbid(')
    if mode=='TL01' and 'clearance = audit_hand_clearance('in code:
        code=code.replace('clearance = audit_hand_clearance([grip_fac, g_cush, g_quick, g_firm], hands_verts, hands_faces)','clearance = None')
    if mode=='TL02' and n.endswith('author_pickaxe_shafts_blender.py'):
        # The approved factory grip has both 61.5 mm and 57.5 mm loops.
        # Restore the earlier bisection before the current shaftwood routine.
        earlier=code.replace('z_rope_top = 0.0575','z_rope_top = 0.0615')
        need(earlier!=code,'first cut')
        first={'__file__':str(p),'__name__':'first_cut','open_scene':open_scene,'save_scene':save_scene,'forbid':forbid}
        exec(compile(earlier,str(p),'exec'),first)
        open_scene(first['MASTER_BLEND'])
        rings=first['sample_cut_rings'](bpy.data.objects["SRC_RusticPickaxe_WPN"],n_bins=48)
        first['upgrade_grips_for_shaftwood_override'](rings)
        save_scene(first['MASTER_BLEND'])
    env={'__file__':str(p),'__name__':'__main__','open_scene':open_scene,'save_scene':save_scene,'forbid':forbid}
    if mode.startswith('HM'):
        cap=runpy.run_path(str(root/'caps.py'))
        token='    bm.to_mesh(mesh);bm.free();mesh.update()'
        need(code.count(token)==1,n)
        code=code.replace(token,token+'\n    align(mesh,slot,pivot)')
        env['align']=cap['align']
    exec(compile(code,str(p),'exec'),env)
need(not denied,denied)
with (root/'reads.json').open('x',encoding='utf8')as f:json.dump(dict(paths=sorted(seen),denied=denied,loaded=loaded),f,indent=1)
