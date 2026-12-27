"""Write new, revision-owned packages. Publication follows the independent readback and comparison."""
from pathlib import Path
import sys,os,gc,gzip,copy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from routes import *
import unreal as u
sys.path.insert(0,str(here.parent/'Stage2R9'))
import import_pg as pg
version=os.environ['PG_REVIEW_PASS']
host=PROD/KEY/'PlayerR1/Review/NativeHost'
if pg.base!=host.resolve() or not (host/'Content').samefile(PROJECT/'Content'):raise RuntimeError('Expected native review host')
E,A,L,S=pg.E,pg.A,pg.L,pg.S
G,B=u.GeometryScript_AssetUtils,u.GeometryScript_BoneWeights
pg.REV_TAG='PG_PlayerR2_'+version
savedfile=batch/(version+'_saved.json')
saved=read(savedfile) if savedfile.exists() else {}
base=read(batch/'Before/modular_outfits.json')
prior=read(batch/'Before/packages.json')
dst=prefix+'/'+version
def load(ref):
    obj=u.load_asset(ref)
    if not obj:raise RuntimeError('Missing '+ref)
    return obj
def save(obj,**data):
    key=obj.get_path_name().split('.')[0]
    if not key.startswith(dst+'/'):raise RuntimeError(key)
    E.set_metadata_tag(obj,'PGRevision',pg.REV_TAG)
    if not E.save_loaded_asset(obj,False):raise RuntimeError('Save '+key)
    saved[key]=dict(asset=obj.get_path_name(),**data)
    write(savedfile,saved)
    u.log('R2_ARM Saved '+key)
def existing(path):
    if not E.does_asset_exist(path):return None
    obj=load(path)
    if E.get_metadata_tag(obj,'PGRevision')!=pg.REV_TAG:raise RuntimeError('Unowned '+path)
    return obj
def pbr(key,maps,tint,roughness,twosided=False):
    folder=dst+'/Surface'
    name='M_PG_FP_'+key
    obj=existing(folder+'/'+name)
    if obj:return obj
    obj=A.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    obj.set_editor_property('used_with_skeletal_mesh',True)
    obj.set_editor_property('two_sided',twosided)
    obj.set_editor_property('use_material_attributes',True)
    def node(kind,x,y):
        return L.create_material_expression(obj,getattr(u,'MaterialExpression'+kind),x,y)
    def link(a,slot,b,pin):
        if not L.connect_material_expressions(a,slot,b,pin):raise RuntimeError(name+' '+slot+' -> '+pin)
    attr=node('MakeMaterialAttributes',0,0)
    L.connect_material_property(attr,'',u.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
    # These maps were authored for the wrap UVs of the 1P hero arms. The shared world plate atlas stays unchanged.
    tex={}
    for i,(suffix,sampler) in enumerate([('BaseColor','COLOR'),('NormalGL','NORMAL'),('ORM','MASKS')]):
        sample=node('TextureSampleParameter2D',-1060,i*320)
        ref='/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/Textures/AT_'+maps+'_'+suffix
        sample.set_editor_property('texture',load(ref))
        sample.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+sampler))
        sample.set_editor_property('sampler_source',u.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        sample.set_editor_property('parameter_name',suffix)
        tex[suffix]=sample
    color=node('Constant3Vector',-730,-120)
    color.set_editor_property('constant',u.LinearColor(*tint,1))
    mult=node('Multiply',-490,0)
    link(color,'',mult,'A');link(tex['BaseColor'],'RGB',mult,'B')
    link(mult,'',attr,'BaseColor')
    link(tex['NormalGL'],'RGB',attr,'Normal')
    link(tex['ORM'],'R',attr,'AmbientOcclusion')
    link(tex['ORM'],'B',attr,'Metallic')
    add=node('Add',-520,610)
    add.set_editor_property('const_b',float(roughness))
    link(tex['ORM'],'G',add,'A')
    sat=node('Saturate',-280,590)
    link(add,'',sat,'');link(sat,'',attr,'Roughness')
    if L.recompile_material(obj):raise RuntimeError(name)
    save(obj,maps=maps,tint=tint,roughness=roughness)
    return obj
mats=dict(PlatinumSteel=pbr('Steel','BluedSteel',(1.38,1.52,1.68),.094),
          BluedSteel=pbr('Recess','BluedSteel',(.65,.71,.82),.16),
          AntiqueGold=pbr('Bronze','AntiqueGold',(.88,.65,.43),.065),
          QuiltedSleeve=pbr('Gambeson','QuiltedSleeve',(1.27,1.16,1.1),.015,True),
          DarkMaille=pbr('Mail','DarkMaille',(.93,1.,1.12),.05,True),
          EbonyLeather=pbr('Leather','EbonyLeather',(2.5,1.65,1.32),.11,True))
def lining(dm,rig):
    d=json.loads(gzip.decompress((src2/'Lining'/(rig+'.json.gz')).read_bytes()))
    _,bones=B.get_all_bones_info(dm)
    ids={str(b.name):int(b.index) for b in bones}
    first=dm.get_vertex_count()
    first_t=dm.get_triangle_count()
    buffers=u.GeometryScriptSimpleMeshBuffers(vertices=[u.Vector(*p) for p in d['positions']],
        normals=[u.Vector(*n) for n in d['normals']],uv0=[u.Vector2D(*uv) for uv in d['uv']],
        triangles=[u.IntVector(*f) for f in d['triangles']])
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm,buffers,0,True)
    if dm.get_triangle_count()!=first_t+len(d['triangles']) or dm.get_vertex_count()!=first+len(d['positions']):
        raise RuntimeError('Incomplete shell '+rig)
    weights={k:[u.GeometryScriptBoneWeight(bone_index=ids[k],weight=1.)] for k in set(d['binding'])}
    for vi,key in enumerate(d['binding']):
        _,ok=B.set_vertex_bone_weights(dm,vi+first,weights[key])
        if not ok:raise RuntimeError('Binding '+rig)
    for fi,slot in enumerate(d['slots']):
        u.GeometryScript_Materials.set_triangle_material_id(dm,fi+first_t,slot,True)
    return d['params']
def create_arm(rig,item):
    ref=base['items'][item]['rig_meshes'][rig]
    if prior.get(ref)!=digest(path_of(ref)):raise RuntimeError('Changed R1 package: '+ref)
    sleeve=item==PIECES[1]
    name='SK_PG_'+('Sleeves_' if sleeve else 'Gauntlets_')+rig
    folder=dst+'/Arms/'+rig
    path=folder+'/'+name
    was=existing(path)
    if was:return was.get_path_name()
    donor=load(ref)
    orig=list(donor.get_editor_property('materials'))
    names=[str(slot.get_editor_property('material_slot_name')) for slot in orig]
    palette=[mats[n.removeprefix('AT_')] for n in names]
    obj=A.duplicate_asset(name,folder,donor)
    params={}
    if sleeve:
        if names[3]!='AT_QuiltedSleeve' or names[5]!='AT_DarkMaille':raise RuntimeError(str(names))
        dm,status=G.copy_mesh_from_skeletal_mesh(donor,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError(ref)
        params=lining(dm,rig)
        opts=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=palette,new_material_slot_names=names,
           enable_recompute_normals=False,enable_recompute_tangents=True,bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON)
        _,status=G.copy_mesh_to_skeletal_mesh(dm,obj,opts,u.GeometryScriptMeshWriteLOD(lod_index=0))
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError(path)
        if not S.regenerate_lod(obj,3,True,False):raise RuntimeError('LOD '+path)
    else:
        slots=list(obj.get_editor_property('materials'))
        for slot,mat in zip(slots,palette):slot.set_editor_property('material_interface',mat)
        obj.set_editor_property('materials',slots)
    if S.get_lod_count(obj)!=3:raise RuntimeError('LOD count '+path)
    save(obj,source=ref,materials=[mat.get_path_name() for mat in palette],params=params,lods=3)
    return obj.get_path_name()
def main():
    doc=copy.deepcopy(base)
    female=doc['body_variants']['kaitlin']['items']
    recipe=female[PIECES[2]]
    folder=dst+'/Legs/Kaitlin'
    for mode in ('','_boot'):
        name='SK_PG_Legs_Kaitlin'+mode
        path=folder+'/'+name
        old=recipe['shoe_fit_meshes'][PIECES[4]]['Kaitlin'] if mode else recipe['rig_meshes']['Kaitlin']
        if prior.get(old)!=digest(path_of(old)):raise RuntimeError(old)
        if not existing(path):
            geo=src2/'Kaitlin'/('Legs.json.gz' if mode else 'LegsStandard.json.gz')
            row=pg.save_skeletal_mesh(geo,old,folder,name,load(pg.POLICY_PATH))
            saved[path]=row;write(savedfile,saved)
        new=path+'.'+name
        # Exact mesh binding, including the tucked tops and any cloak underlayers.
        for row in female.values():
            for field in ('pants_mesh_fit_meshes','underlayer_meshes'):
                pairs=row.get(field,{})
                if old in pairs:pairs[new]=copy.deepcopy(pairs[old])
        for route in [recipe['rig_meshes'],*recipe['shoe_fit_meshes'].values()]:
            if route.get('Kaitlin')==old:route['Kaitlin']=new
    for rig in sorted(paths,key=lambda s:s not in ('ASH12','M4')):
        for item in (PIECES[1],PIECES[3]):
            new=create_arm(rig,item)
            for m in (doc['items'],female):
                m[item]['rig_meshes'][rig]=new
        write(batch/(version+'_partial.json'),doc)
        gc.collect();u.SystemLibrary.collect_garbage()
    write(batch/(version+'.json'),doc)
    u.log('R2_ARM READY '+version+' '+str(len(saved)))
main()
