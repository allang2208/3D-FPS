"""Edge-only material graft for the active closed and 16-face held alchemy book."""
from pathlib import Path
import unreal as u
import json,os
headless=os.environ.get('ALCHEMY_BINDING_HEADLESS')=='1'
if not headless and u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():
    raise RuntimeError('Active PIE: deferred, no changes')
art=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction'))
src=art/'SourceAssets/Items/SpellbookEvildeer/20261212-Binding'
batch=art/'SpellbookEvildeer/20261212-Binding'
batch.mkdir(parents=True,exist_ok=True)
book='/Game/Weapons/SpellbookEvildeer20261009'
new=book+'/Binding20261212'
original=book+'/Materials/M_BookCover'
base=book+'/Textures/T_BookCover_'
source_closed=book+'/Meshes/SM_Spellbook_Alchemy_Closed'
source_opened=book+'/PagesV1/Meshes/SK_Spellbook_Alchemy_16Pages'
closed=new+'/SM_Alchemy_Edged'
opened=new+'/SK_Alchemy_Edged_16Pages'
parent=new+'/M_AlchemyEdge'
tag='AlchemyBindingSource'
E=u.EditorAssetLibrary
L=u.MaterialEditingLibrary
A=u.AssetToolsHelpers.get_asset_tools()
names=[new+'/T_AlchemyEdge_Border',new+'/T_AlchemyEdge_N',parent]
dirty={p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
for path in [*names,closed,opened]:
    if path in dirty:
        raise RuntimeError('Unsaved asset: '+path)
    if E.does_asset_exist(path) and E.get_metadata_tag(E.load_asset(path),tag)!=src.name:
        raise RuntimeError('Other production asset: '+path)
def load(path):
    ob=E.load_asset(path)
    if not ob:
        raise RuntimeError('Missing '+path)
    return ob
def cover_index(slots):
    selected=[i for i,slot in enumerate(slots) if slot.material_interface and
              slot.material_interface.get_path_name().split('.')[0] in (original,parent)]
    if len(selected)!=1:
        raise RuntimeError('Expected exactly one original cover slot')
    return selected[0]
if not E.does_directory_exist(new):
    E.make_directory(new)
saved=[]
def persist(obj,owned=True):
    if owned:
        E.set_metadata_tag(obj,tag,src.name)
    if not E.save_loaded_asset(obj,False):
        raise RuntimeError('Failed saving '+obj.get_name())
    saved.append(obj.get_path_name())
    u.log('BINDING_SAVED '+saved[-1])
tex=[]
for i,p in enumerate(names[:2]):
    name=p.rsplit('/',1)[1]
    t=u.AssetImportTask()
    t.automated=True
    t.filename=str(src/(name+'.png'))
    t.destination_path=new
    t.destination_name=name
    t.replace_existing=E.does_asset_exist(p)
    t.save=False
    A.import_asset_tasks([t])
    tx=load(p)
    tx.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP if i else u.TextureCompressionSettings.TC_BC7)
    tx.set_editor_property('compression_no_alpha',bool(i))
    tx.set_editor_property('srgb',not i)
    tx.set_editor_property('flip_green_channel',bool(i))
    tx.set_editor_property('never_stream',False)
    persist(tx)
    tex.append(tx)
mat=load(parent) if E.does_asset_exist(parent) else A.create_asset('M_AlchemyEdge',new,u.Material,u.MaterialFactoryNew())
for node in list(L.get_material_expressions(mat)):
    L.delete_material_expression(mat,node)
mat.set_editor_property('two_sided',load(original).get_editor_property('two_sided'))
mat.set_editor_property('used_with_skeletal_mesh',True)
def node(name,x,y,**kwargs):
    n=L.create_material_expression(mat,getattr(u,'MaterialExpression'+name),x,y)
    for k,v in kwargs.items():n.set_editor_property(k,v)
    return n
def sample(t,kind,x,y):
    return node('TextureSample',x,y,texture=t,sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+kind))
def wire(pin,to,socket):
    n,channel=pin if isinstance(pin,tuple) else (pin,'')
    if not L.connect_material_expressions(n,channel,to,socket):raise RuntimeError('Unbound '+socket)
def op(key,a,b,x,y):
    n=node(key,x,y)
    wire(a,n,'A')
    if isinstance(b,float):n.set_editor_property('const_b',b)
    else:wire(b,n,'B')
    return n
edge=sample(tex[0],'COLOR',-1810,-410)
relief=sample(tex[1],'NORMAL',-1000,665)
mask=op('Subtract',(edge,'A'),1/255,-1260,-566)
metal=node('Saturate',-1270,-141)
wire(op('Multiply',(edge,'R'),1.96,-1510,-141),metal,'')
rough=op('Subtract',node('Constant',-1440,104,r=.65),op('Multiply',metal,.335,-1190,47),-918,95)
for i,(channel,kind,part,border,prop) in enumerate([
    ('BaseColor','COLOR','RGB',(edge,'RGB'),'BASE_COLOR'),
    ('Metallic','MASKS','R',metal,'METALLIC'),
    ('Roughness','MASKS','R',rough,'ROUGHNESS'),
    ('Normal','NORMAL','RGB',(relief,'RGB'),'NORMAL')]):
    y=-410+294*i
    source=sample(load(base+channel),kind,-720,y)
    mix=op('LinearInterpolate',(source,part),border,-365,y)
    wire(mask,mix,'Alpha')
    if not L.connect_material_property(mix,'',getattr(u.MaterialProperty,'MP_'+prop)):
        raise RuntimeError('Cannot set '+prop)
L.recompile_material(mat)
persist(mat)
# Duplicate only the held book into a private folder. Never save the shared sources.
def copy_of(path,target):
    if E.does_asset_exist(target):
        return load(target)
    obj=E.duplicate_asset(path,target)
    if not obj or obj.get_path_name().split('.')[0]!=target:
        raise RuntimeError('Could not create dedicated copy '+target)
    return obj
sm=copy_of(source_closed,closed)
ic=cover_index(sm.static_materials)
sm.set_material(ic,mat)
persist(sm)
sk=copy_of(source_opened,opened)
slots=list(sk.get_editor_property('materials'))
io=cover_index(slots)
slots[io].set_editor_property('material_interface',mat)
sk.set_editor_property('materials',slots)
persist(sk)
(batch/'import.json').write_text(json.dumps(dict(saved=saved,source_packages=[source_closed,source_opened],
    slot_closed=ic,slot_16pages=io,runtime_tested=False),indent=2),encoding='utf8')
u.log('BINDING_COMPLETE '+str(batch/'import.json'))
