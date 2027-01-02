"""Local Blender production step. The caller stages only the approved inputs."""
from pathlib import Path
import os, sys, json, hashlib
import bpy
HOME=Path.cwd().resolve()
if Path(__file__).resolve().parent!=HOME or HOME.parent.parent.name!='RoastRack-01a2cd38':
    raise RuntimeError('Use the production runner')
tag=sys.argv[sys.argv.index('--')+1]
runtime=Path(bpy.app.binary_path).resolve().parent
seen=set()
def guard(action,args):
    if action in ('socket.connect','subprocess.Popen','os.system'):
        raise PermissionError(action)
    if action=='open' and not isinstance(args[0],int):
        p=Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(HOME):
            seen.add(p.relative_to(HOME).as_posix())
        elif not p.is_relative_to(runtime):
            raise PermissionError(p)
sys.addaudithook(guard)
def need(value,detail):
    if not value:raise ValueError(detail)
def open_scene(p):
    bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False)
    need(not bpy.data.libraries,'External library')
    bpy.context.preferences.filepaths.save_version=0
def operate(path,text):
    exec(compile(text,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
def text(p):
    return p.read_text(encoding='utf-8-sig')
def run_rack():
    stage=HOME/'RackSource/Campfire_RoastingRack'
    # Independently rebuild base geometry; keep approved UV and split normals in the two rack-only inputs.
    draft=HOME/'unwrapped'
    draft.mkdir()
    p=stage/'scripts/export.py'
    code=text(p)
    code=code[:code.index("R='/workspace")]+"O="+repr(str(stage))+"\n"+code[code.index("bpy.ops.wm.open_mainfile"):]
    code=code.replace("O+'/Campfire_RoastingRack_Editable.blend')","O+'/Campfire_RoastingRack_Editable.blend',load_ui=False,use_scripts=False)")
    code=code.replace('dg=bpy.context.evaluated_depsgraph_get()', 'O='+repr(str(draft))+'\ndg=bpy.context.evaluated_depsgraph_get()')
    operate(p,code)
    p=HOME/'prepare_assets.py'
    code=text(p)
    code="import bpy,bmesh,json\nfrom mathutils import Vector, Matrix\nfrom pathlib import Path\nROOT=Path.cwd()\nOUT=ROOT/'Prepared'\nEXTRACT=ROOT/'RackSource'\nreport={'rack':{}}\n"+code[code.index("RACK = EXTRACT"):]
    code=code.replace("RACK / 'Campfire_RoastingRack_Editable.blend'))","RACK / 'Campfire_RoastingRack_Editable.blend'),load_ui=False,use_scripts=False)")
    operate(p,code)
    p=HOME/'prepare_rack_preview.py'
    code=text(p).replace("ROOT=Path('D:/FPS3D/FPSGAME/SourceAssets/CampfireCooking20261014')","ROOT=Path.cwd()")
    code=code.replace('filepath=str(SOURCE))','filepath=str(SOURCE),load_ui=False,use_scripts=False)')
    need('D:/' not in code and 'VaultCache' not in code,p)
    operate(p,code)
    return {'combined':json.loads((HOME/'rack-preview.json').read_bytes()),'parts':json.loads((HOME/'preparation.json').read_bytes())['rack']}
def model(file,name,material,target,roast=False):
    open_scene(HOME/file)
    obj,=[o for o in bpy.context.scene.objects if o.type=='MESH']
    need(len(obj.data.materials)==1 and obj.data.materials[0].name==material, obj.data.materials[:])
    obj.name=name
    m=obj.data.materials[0]
    if roast:
        m.name='MatID_1'
    textures={}
    if not roast:
        for src in sorted((HOME/'Textures').glob('T_*.png')):
            textures[src.name]=hashlib.sha256(src.read_bytes()).hexdigest()
    for im in bpy.data.images:
        if not im.packed_file:
            if im.source=='FILE' and Path(im.filepath).name in textures:im.filepath='//Textures/'+Path(im.filepath).name
            continue
        data=im.packed_file.data
        filename=Path(im.filepath).name
        # Read four original JPEG streams from the editable master.
        if roast:
            src=HOME/'Textures'/filename
            need(filename.startswith('Roasted_Chicken_Leg_') and filename.endswith('.jpg'),filename)
            with src.open('xb')as out:out.write(data)
        else:
            if not filename.endswith('.png') or not filename.startswith('T_'):continue
            src=HOME/'Textures'/filename
            need(src.read_bytes()==data,filename)
        textures[filename]=hashlib.sha256(data).hexdigest()
        if roast:
            im.unpack(method='REMOVE')
            im.filepath=str(src)
            im.reload()
            need(list(im.size)==[4096,4096],im.name)
            im.pack()
            im.filepath_raw='//Textures/'+filename
        else:
            im.filepath_raw='//Textures/'+filename
    if roast:
        need(len(textures)==4,textures)
        # Keep the studio shading untouched. AO is an explicit fifth UE input.
        for im in list(bpy.data.images):
            if im.source=='FILE' and not im.packed_file:
                need(not any(n.type=='TEX_IMAGE' and n.image==im for n in m.node_tree.nodes),im.name)
                bpy.data.images.remove(im)
    else:
        need(len(textures)==3,textures)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bpy.context.view_layer.update()
    coords=[list(obj.matrix_world@v.co)for v in obj.data.vertices]
    mesh=obj.data
    mesh.calc_loop_triangles()
    facts=dict(name=name,material=m.name,slot=target,vertices=len(mesh.vertices),faces=len(mesh.polygons),triangles=len(mesh.loop_triangles),
               boundsM=[[fn(x[i] for x in coords)for i in range(3)]for fn in (min,max)],uv=[u.name for u in mesh.uv_layers],textures=textures)
    bpy.ops.wm.save_as_mainfile(filepath=str(HOME/('Local_'+name+'.blend')),relative_remap=False)
    options=dict(filepath=str(HOME/'Prepared'/(name+'.fbx')),use_selection=True,object_types={'MESH'},
        add_leaf_bones=False,apply_unit_scale=True,axis_forward='-Y',axis_up='Z',bake_anim=False,use_mesh_modifiers=True)
    if roast:options['path_mode']='STRIP'
    need('FINISHED'in bpy.ops.export_scene.fbx(**options),name)
    return facts
if tag=='RACK':facts=run_rack()
elif tag=='CHICKEN':
    facts=[model('RawChickenLeg_Editable.blend','SM_RawChickenLeg','M_RawChickenLeg','M_RawChickenLeg'),
           model('roasted_chicken_leg_Icon.blend','SM_RoastedChickenLeg','RoastedChickenLegOriginalPBR','M_RoastedChickenLeg',True)]
elif tag=='SPOIL':
    facts=[model('SpoiledFood_Editable.blend','SM_SpoiledFood','M_SpoiledFood_Author','M_SpoiledFood')]
else:raise ValueError(tag)
with (HOME/'generated.json').open('x',encoding='utf8')as out:
    json.dump(dict(tag=tag,version=bpy.app.version_string,details=facts,pythonPaths=sorted(seen)),out,indent=2,ensure_ascii=False)
