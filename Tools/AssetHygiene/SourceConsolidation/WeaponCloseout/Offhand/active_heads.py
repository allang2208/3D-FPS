"""Reconstruct the currently selected axe heads. Never import or write game files."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from rebuild import *
from PIL import Image
BASE='FData/ArtProduction/'
CUR='OneHandAxe20261101/SwiftCrescentFactoryFinish20261122/'
LEAF=BASE+'SourceAssets/Weapons/'+CUR
BATCH=BASE+CUR
R5=BASE+'HatchetSharedHeadsV2_20261207/'
TW='Tools/Weapons/HatchetSharedHeadsV2_20261207/'
GH=A+'GhostScythe20261104/'
G=GH+'MeshyBladeJointR11/'
def active(d):
    roles=('BaseColor','Normal','ORM')
    inputs=[BATCH+'factory-bindings.json',F+'texture_recipe.json']+[LEAF+n for n in ('author_finish.py','author_model.py','surface.npz','finish-fields.npz')]
    inputs+=[BATCH+'Factory/'+role+'.tga'for role in roles]
    inputs+=[R5+'surface_'+k+'.npz'for k in ('HeavyCleaver','FoldedArc')]+[TW+'author_hatchet_heads_v2.py',A+'ModulesV1/modules.json']
    inputs+=[GH+'MeshyBloodmoonR10/GhostScythe_Bloodmoon_Assembly.blend',G+'Source/export_joint.py',G+'Source/fitted.npz',G+'model.json']
    inputs+=[G+'Textures/T_GhostScythe_Joint_R11_'+r+'.png'for r in roles]
    pins=copy(d,inputs)
    out={}
    for k in ('author_finish.py','author_model.py'):
        p=local(d,LEAF+k)
        code=text(p).replace("Path(os.environ['FPSGAME_PROJECT'])","Path.cwd()").replace("Path(os.environ['CRESCENT_BATCH'])","Path.cwd()/"+repr(BATCH))
        if k=='author_model.py':code=code.split("scene.render.engine='CYCLES'")[0]
        req('bpy.ops.render.render'not in code,k)
        p.write_text(code,encoding='utf8')
        (p.parent/'Textures').mkdir(exist_ok=True)
        launch(d,LEAF+k,k=='author_model.py')
    for r in roles:
        n=LEAF+'Textures/T_SwiftCrescent_Leaf_'+r+'.png'
        req(np.array_equal(np.asarray(Image.open(local(d,n))),np.asarray(Image.open(src(n)))),n)
        out[r]=sha(local(d,n))
    leaf=LEAF+'Export/SM_TacticalHatchet_Head_SwiftCrescent_Leaf.fbx'
    out['Leaf']=fbx(local(d,leaf),src(leaf))
    print('leaf ok',flush=True)
    name=TW+'author_hatchet_heads_v2.py'
    p=d/name
    code=re.sub(r'^ROOT = Path.+','ROOT = Path.cwd()',text(p),flags=re.M)
    code=re.sub(r'^ART_DIR = Path.+','ART_DIR = Path.cwd()/'+repr(R5),code,flags=re.M)
    code=code[:code.index('def bake_pbr(')]+"""
bpy.ops.wm.read_factory_settings(use_empty=True)
for kind,obj_name,slot in SPECS:
    obj,_=build_solid_object(kind,obj_name,slot)
    obj.data.materials.append(bpy.data.materials.new(slot))
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bpy.ops.export_scene.fbx(filepath=str(EXPORT_DIR/(obj_name+'.fbx')),use_selection=True,object_types={'MESH'},mesh_smooth_type='FACE',use_tspace=True,path_mode='STRIP',apply_unit_scale=True,bake_space_transform=False,add_leaf_bones=False)
"""
    p.write_text(code,encoding='utf8')
    launch(d,name,True)
    for k in ('HeavyCleaver','FoldedArc'):
        n=R5+'Export/SM_TacticalHatchet_Head_'+k+'_R5.fbx'
        out[k]=fbx(d/n,src(n))
    print('steel ok',flush=True)
    config=read(d/G/'model.json')
    n=G+'Export/'+Path(config['fbx']).name
    config['fbx']=str(d/n)
    (d/G/'model.json').write_text(json.dumps(config),encoding='utf8');(d/G/'Export').mkdir()
    p=d/G/'Source/export_joint.py'
    p.write_text(text(p).split("for name in ['SM_TacticalHatchet_Grip_Factory'")[0],encoding='utf8')
    launch(d,G+'Source/export_joint.py',True)
    out['Ghost']=fbx(d/n,src(n))
    only(out,d,pins)
if __name__=='__main__':
    req(re.fullmatch('[a-zA-Z0-9_-]{1,40}',sys.argv[1]),'job')
    d=WORK/sys.argv[1]
    req(d.resolve()==d and not d.exists(),d);active(d)
