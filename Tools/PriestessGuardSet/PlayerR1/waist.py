"""Targeted shirt hem and independent belt fits. No changes to the donor packages."""
import sys, math, gc, copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from publish_wear import install
import unreal as u

E,A,G=u.EditorAssetLibrary,u.AssetToolsHelpers.get_asset_tools(),u.GeometryScript_AssetUtils
B,Q,L=u.GeometryScript_BoneWeights,u.GeometryScript_MeshQueries,u.GeometryScript_List
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
config_path=DATA/'modular_outfits.json'
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=PROJECT.resolve():raise RuntimeError('Expected FPSGAME')
original=config_path.read_bytes()
config=json.loads(original)
profiles=read(OUT/'waist_profiles.json')
manifest=BATCH/'waist.json'
done=read(manifest) if manifest.exists() else {}
def smooth(t):
    a=max(0.,min(1.,t))
    return a*a*(3.-2.*a)

def coordinate(dx,dy):
    t=math.atan2(dy,dx)*96/(2*math.pi)%96
    a=math.floor(t)
    return a%96,(a+1)%96,t-a

def value(ring,coord):
    i,j,w=coord
    return ring[i]*(1-w)+ring[j]*w

def follow(dm,index,names,guide,coord,alpha):
    i,j,w=coord
    _,binds,valid=B.get_vertex_bone_weights(dm,index)
    if not valid:return
    ws={b.bone_index:b.weight*(1.-alpha) for b in binds}
    for ring,gain in ((i,1.-w),(j,w)):
        for name,mass in guide[ring].items():
            if name in names:
                k=names[name]
                ws[k]=ws.get(k,0.)+alpha*gain*mass
    keep=sorted(ws.items(),key=lambda pair:-pair[1])[:8]
    norm=sum(mass for k,mass in keep)
    if norm>1.e-5:
        B.set_vertex_bone_weights(dm,index,[u.GeometryScriptBoneWeight(bone_index=k,weight=mass/norm) for k,mass in keep if mass>1.e-6])

def deform(dm,profile,kind,arrow):
    _,v,_=Q.get_all_vertex_positions(dm,False)
    points=L.convert_vector_list_to_array(v)
    _,bones=B.get_all_bones_info(dm)
    names={str(b.name):b.index for b in bones}
    cx,cy=profile['center']
    top=profile['top']
    for i,p in enumerate(points):
        dx,dy=p.x-cx,p.y-cy
        r=math.hypot(dx,dy)
        if r<1:continue
        coord=coordinate(dx,dy)
        if kind=='belt':
            offset=value(profile['belt'],coord)
            a=0. if not arrow else smooth((-dx-19.)/6.)
            points[i]=u.Vector(p.x+(1.-a)*dx*offset/r+(arrow[0]*a if arrow else 0.),
                               p.y+(1.-a)*dy*offset/r+(arrow[1]*a if arrow else 0.),p.z)
        else:
            if p.z>top+4.8 or r>22:continue
            # Retain the external carrier, the jacket shell and the sleeves. The existing
            # tucked donor provides a closed inner hem and the original skin and face masks.
            inner=value(profile['waist'],coord)-.52
            if r>inner+2.6:continue
            influence=smooth((top+4.8-p.z)/5.4)*smooth((inner+2.6-r)/1.6)
            if influence<.0001:continue
            radius=r+max(-2.1,min(.95,(inner-r)*.85))*influence
            points[i]=u.Vector(cx+dx*radius/r,cy+dy*radius/r,max(p.z,top-3.3+(p.z-top)*.09))
            follow(dm,i,names,profile['weights'],coord,influence*.93)
    u.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(dm,L.convert_array_to_vector_list(points))
    u.GeometryScript_Normals.recompute_normals(dm,u.GeometryScriptCalculateNormalsOptions())

def tailored(src,rig,label,kind,arrow=None):
    name='SK_PG_'+rig+'_'+label
    folder=BASE+'/Waist/'+rig
    key=folder+'/'+name
    if E.does_asset_exist(key):
        if name in done and done[name]['source']==src:return done[name]['asset']
        raise RuntimeError('Other revision at '+key)
    donor=u.load_asset(src)
    dest=A.duplicate_asset(name,folder,donor)
    lods=S.get_lod_count(donor)
    options=u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=False,enable_recompute_tangents=True,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON)
    # Belts have three explicitly authored meshes (detail plates only at LOD0).
    # Tucked tops use the donor's reduction policy and an unmodified section table.
    for lod in range(lods if kind=='belt' else 1):
        dm,status=G.copy_mesh_from_skeletal_mesh(donor,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD(lod_index=lod))
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Read '+src)
        deform(dm,profiles[rig],kind,arrow)
        _,status=G.copy_mesh_to_skeletal_mesh(dm,dest,options,u.GeometryScriptMeshWriteLOD(lod_index=lod))
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Write '+key)
    if rig=='Jason' and label in ('ue_field_sweater_charcoal_world','ue_field_sweater_charcoal_owner'):
        # The old imported lower sections survived regeneration, even exceeding LOD0.
        policy=u.load_asset('/Game/Characters/ModularOutfit20260924/Wardrobe20261226/WorldR1/Policies/DA_Wear_World_general')
        if not policy:raise RuntimeError('Missing approved waist LOD policy')
        dest.set_editor_property('lod_settings',None)
        if lods>1 and not S.remove_lods(dest,list(range(lods-1,0,-1))):raise RuntimeError('Old LODs '+key)
        if S.get_lod_count(dest)!=1:raise RuntimeError('Retained LODs '+key)
        dest.set_editor_property('lod_settings',policy)
        if not S.regenerate_lod(dest,3,False,False) or S.get_lod_count(dest)!=3:raise RuntimeError('LOD '+key)
    elif kind!='belt' and lods>1 and not S.regenerate_lod(dest,lods,True,False):raise RuntimeError('LOD '+key)
    E.set_metadata_tag(dest,'PGWaistSource',src)
    if not E.save_loaded_asset(dest,False):raise RuntimeError(key)
    done[name]=dict(asset=dest.get_path_name(),source=src,lods=lods)
    write(manifest,done)
    u.log('PG_PLAYER '+key)
    return done[name]['asset']

for rig,group in [('Jason',config),('Kaitlin',config['body_variants']['kaitlin'])]:
    items=group['items']
    pants=items[PIECES[2]]
    variants={pants['rig_meshes'][rig]}|{fit[rig] for fit in pants['shoe_fit_meshes'].values()}
    for k,row in items.items():
        if 'pants_fit_default' in row and row.get('slot')==7:
            pair={}
            for tag,field in [('world','rig_meshes'),('owner','owner_body_meshes')]:
                src=row['pants_fit_default'][field][rig]
                pair[field]={rig:tailored(src,rig,k+'_'+tag,'tuck')}
            row.setdefault('pants_fit_meshes',{})[PIECES[2]]=pair
            for ref in variants:row.setdefault('pants_mesh_fit_meshes',{})[ref]=pair
        if row.get('slot')!=10 or AT+'cuirass' not in row.get('shirt_fit_meshes',{}):continue
        fit=copy.deepcopy(row['shirt_fit_meshes'][AT+'cuirass'])
        motion=fit.get('quiver_motion')
        shift=None
        if motion:
            cx,cy=profiles[rig]['center']
            x,y,_=motion['pivot']
            delta=value(profiles[rig]['belt'],coordinate(x-cx,y-cy))
            shift=[delta*v for v in motion['outward']]
            def move(v):return [v[i]+shift[i] for i in range(3)]
            for prop in ('pivot','bounds_min','bounds_max'):
                motion[prop]=move(motion[prop])
            motion['arrow_tips']=[move(v) for v in motion['arrow_tips']]
        ref=tailored(fit['rig_meshes'][rig],rig,k,'belt',shift)
        for field in ('rig_meshes','owner_body_meshes'):fit[field]={rig:ref}
        row['shirt_fit_meshes'][PIECES[1]]=fit
        gc.collect()
install(config_path,original,config)
u.log('PG_PLAYER waist routes installed '+str(len(done)))
