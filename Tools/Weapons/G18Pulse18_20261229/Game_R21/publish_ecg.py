"""Create or update the dedicated Pulse-18 Slate material without touching receiver assets."""
import unreal as u
from pathlib import Path
import json,sys,shutil
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0,str(root/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
src=Path(__file__).resolve().parent
# The segmented rail was retired in R26. Its replacement is a separate
# instance of the loader material drawn by the common weapon cue.
trace_code=(src.parent/'Game_R26'/'pulse_ecg.hlsl').read_text(encoding='utf8')
out=root/'Work/G18Pulse18_20261229/Game_R21'
folder='/Game/Weapons/G18/Pulse18_20261229/HUD'
name='M_P18_Heartbeat'
package=folder+'/'+name
assets=u.EditorAssetLibrary
lib=u.MaterialEditingLibrary
exists=assets.does_asset_exist(package)
if exists:
    original=root/'Content'/(package[6:]+'.uasset')
    backup=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/G18Pulse18_20261229/Game_R21')/'Before'/original.relative_to(root)
    if not backup.exists():
        backup.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(original,backup)
    mat=assets.load_asset(package)
    if not isinstance(mat,u.Material):raise TypeError(package)
    # The receiver component preloads the material. Keep the rooted graph,
    # updating only our code node so existing pin identities remain valid.
    program=None
    todo=[lib.get_material_property_input_node(mat,u.MaterialProperty.MP_EMISSIVE_COLOR)]
    seen=set()
    while todo:
        node=todo.pop()
        if not node or node.get_path_name() in seen:continue
        seen.add(node.get_path_name())
        if isinstance(node,u.MaterialExpressionCustom) and node.get_editor_property('description')=='Pulse 18 | ECG and charge rail':
            program=node
            break
        todo.extend(lib.get_inputs_for_material_expression(mat,node))
    if not program:raise RuntimeError('ECG material graph has changed')
    program.set_editor_property('code',trace_code)
    inputs={str(pin.get_editor_property('input_name')):True for pin in program.get_editor_property('inputs')}
else:
    mat=u.AssetToolsHelpers.get_asset_tools().create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    if not mat:raise RuntimeError('Unable to create '+package)
    mat.set_editor_property('material_domain',u.MaterialDomain.MD_UI)
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
    def expr(cls,x,y):return lib.create_material_expression(mat,cls,x,y)
    def link(start,pin,end,socket):
        if not lib.connect_material_expressions(start,pin,end,socket):raise RuntimeError('Cannot connect '+socket)
    inputs={'UV':expr(u.MaterialExpressionTextureCoordinate,-850,-660)}
    accent=expr(u.MaterialExpressionVectorParameter,-850,-520)
    accent.set_editor_property('parameter_name','SignalColor')
    accent.set_editor_property('default_value',u.LinearColor(.025,.74,.84,1))
    inputs['Signal']=accent
    for i,(key,value) in enumerate(dict(Stage=1,Count=6,Beat=.02,HitAge=.07,EventKind=0,ReleaseAge=1).items()):
        var=expr(u.MaterialExpressionScalarParameter,-850,-300+i*150)
        var.set_editor_property('parameter_name',key)
        var.set_editor_property('default_value',float(value))
        inputs[key]=var
    program=expr(u.MaterialExpressionCustom,-420,-290)
    program.set_editor_property('description','Pulse 18 | ECG and charge rail')
    program.set_editor_property('code',trace_code)
    program.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT4)
    ports=[]
    for key in inputs:
        port=u.CustomInput();port.set_editor_property('input_name',key);ports.append(port)
    program.set_editor_property('inputs',ports)
    for key,node in inputs.items():link(node,'',program,key)
    vc=expr(u.MaterialExpressionVertexColor,-100,230)
    for y,alpha,prop in [(-200,False,u.MaterialProperty.MP_EMISSIVE_COLOR),(0,True,u.MaterialProperty.MP_OPACITY)]:
        part=expr(u.MaterialExpressionComponentMask,-70,y)
        for c in 'rgba':part.set_editor_property(c,(c=='a')==alpha)
        link(program,'',part,'')
        times=expr(u.MaterialExpressionMultiply,170,y)
        link(part,'',times,'A')
        link(vc,'A' if alpha else '',times,'B')
        if not lib.connect_material_property(times,'',prop):raise RuntimeError('Material property '+str(prop))
    lib.layout_material_expressions(mat)
lib.recompile_material(mat)
if not assets.save_loaded_asset(mat,False):raise RuntimeError('Save failed')
(out/'ecg_saved.json').write_text(json.dumps({'asset':package,'saved':True,'updated':exists,'inputs':list(inputs)},indent=2),encoding='utf8')
