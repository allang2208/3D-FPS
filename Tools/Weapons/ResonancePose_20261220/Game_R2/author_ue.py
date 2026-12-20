"""Offline production host, mounted Resonance R2 only."""
import unreal as u
import os,json,gzip,hashlib,gc,time,array
from pathlib import Path
src=Path(os.environ['LOCK_SRC']);batch=Path(os.environ['LOCK_BATCH']);mode=os.environ['LOCK_MODE']
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(batch/'Stage').resolve():raise RuntimeError('isolated project required')
plan=json.loads((batch/'plan.json').read_text('utf8'))
E=u.EditorAssetLibrary
G=AU=u.GeometryScript_AssetUtils
B=u.GeometryScript_BoneWeights
LU=u.GeometryScript_List
Q=u.GeometryScript_MeshQueries
MATS=u.GeometryScript_Materials
ED=u.GeometryScript_MeshEdits
NRM=u.GeometryScript_Normals
SM_SUB=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def load(path):
    o=u.load_asset(path)
    if not o:raise RuntimeError('Missing '+path)
    return o
def pack(t):
    p,q,s=t.translation,t.rotation,t.scale3d
    return [p.x,p.y,p.z,q.x,q.y,q.z,q.w,s.x,s.y,s.z]
def read(obj):
    dm,status=AU.copy_mesh_from_static_mesh(obj,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=0))
    if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Read '+str(obj))
    return dm
def write(dm,path):
    p=LU.convert_vector_list_to_array(Q.get_all_vertex_positions(dm,False)[1]);f=LU.convert_triangle_list_to_array(Q.get_all_triangle_indices(dm,False)[1])
    ids=LU.convert_index_list_to_array(MATS.get_all_triangle_material_i_ds(dm)[1])
    with path.open('wb') as h:
        array.array('i',[len(p),len(f)*3]).tofile(h)
        array.array('f',(c for v in p for c in (v.x*10.,v.y*10.,v.z*10.))).tofile(h)
        array.array('i',(c for v in f for c in (v.x,v.y,v.z))).tofile(h)
        array.array('i',ids).tofile(h)
    return len(f)

def export():
    for name,path in plan['grips'].items():
        dest=batch/'Input'/(name+'.bin')
        if dest.exists():continue
        asset=load(path)
        dm=read(asset);nt=write(dm,dest)
        u.log('RESONANCE_GRIP '+name+' '+str(nt))
    for name,path in plan['hands'].items():
        dest=batch/'Input'/(name+'.json.gz')
        if dest.exists():continue
        asset=load(path)
        dm,status=G.copy_mesh_from_skeletal_mesh(asset,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Read '+path)
        _,pv,_=Q.get_all_vertex_positions(dm,False);ps=LU.convert_vector_list_to_array(pv)
        _,tv,_=Q.get_all_triangle_indices(dm,False);ts=LU.convert_triangle_list_to_array(tv)
        _,bones=B.get_all_bones_info(dm);names={b.index:str(b.name) for b in bones}
        data={'path':asset.get_path_name(),'positions':[[v.x,v.y,v.z] for v in ps],'triangles':[[t.x,t.y,t.z] for t in ts],
          'rest':{str(b.name):pack(b.world_transform) for b in bones},
          'parents':{str(b.name):names.get(b.parent_index) for b in bones},'weights':[]}
        for i in range(len(ps)):
            _,ws,ok=B.get_vertex_bone_weights(dm,i)
            if not ok:raise RuntimeError('Weights '+name)
            data['weights'].append({names[t.bone_index]:t.weight for t in ws if t.weight>0})
        with gzip.open(dest,'wt',encoding='utf-8',compresslevel=2) as f:json.dump(data,f,separators=(',',':'))
        u.log('RESONANCE_HAND '+name+' '+str(len(ps)))
        gc.collect()
if mode=='inputs':export()

def produce():
    jobs=json.loads((batch/'mesh_jobs.json').read_text())
    small={'akm_0','svd_0','pkm_lowpoly_0','lmg201_0','m249_0','saiga12k_0','a762_0'}
    for key,j in jobs.items():
        if mode=='compact' and key not in small:continue
        fn=src/(key+'.xyz')
        signature=hashlib.sha256(fn.read_bytes()).hexdigest()
        note=batch/'Release'/(key+'.json')
        if note.exists() and json.loads(note.read_text()).get('signature')==signature and E.does_asset_exist(j['package']):continue
        u.log('RS_AUTHOR '+key)
        donor=load(j['mesh']);dm=read(donor)
        pts=LU.convert_vector_list_to_array(Q.get_all_vertex_positions(dm,False)[1])
        if dm.get_triangle_count()!=j['tri'] or len(pts)!=j['points']:raise RuntimeError('Topology changed '+key)
        xyz=array.array('f');xyz.frombytes(fn.read_bytes())
        pts=[u.Vector(x,y,z) for x,y,z in zip(xyz[0::3],xyz[1::3],xyz[2::3])]
        ED.set_all_mesh_vertex_positions(dm,LU.convert_array_to_vector_list(pts))
        NRM.recompute_normals(dm,u.GeometryScriptCalculateNormalsOptions())
        target=j['package']
        if E.does_asset_exist(target):
            asset=load(target)
            opts=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=False,enable_recompute_normals=False,enable_recompute_tangents=True)
            _,status=AU.copy_mesh_to_static_mesh(dm,asset,opts,u.GeometryScriptMeshWriteLOD())
        else:
            opts=u.GeometryScriptCreateNewStaticMeshAssetOptions(enable_recompute_normals=False,enable_recompute_tangents=True,enable_collision=False)
            asset,status=u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm,target,opts)
        if status!=u.GeometryScriptOutcomePins.SUCCESS or not asset:raise RuntimeError(target+' failed')
        asset.set_editor_property('static_materials',list(donor.static_materials))
        cfg=SM_SUB.get_lod_build_settings(asset,0)
        cfg.set_editor_property('use_full_precision_u_vs',True)
        cfg.set_editor_property('use_high_precision_tangent_basis',True)
        cfg.set_editor_property('recompute_normals',False)
        cfg.set_editor_property('recompute_tangents',True)
        cfg.set_editor_property('generate_lightmap_u_vs',False)
        SM_SUB.set_lod_build_settings(asset,0,cfg)
        red=u.StaticMeshReductionOptions()
        red.auto_compute_lod_screen_size=False
        red.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=pct,screen_size=size) for pct,size in [(1.,1.),(.36,.31),(.11,.12),(.032,.045)]]
        SM_SUB.set_lods(asset,red)
        E.set_metadata_tag(asset,'ResonanceR2',signature)
        if not E.save_loaded_asset(asset,False):raise RuntimeError('Save failure '+target)
        entry=dict(package=target,signature=signature,original=j['mesh'],lods=SM_SUB.get_lod_count(asset),materials=[s.material_interface.get_path_name() if s.material_interface else None for s in asset.static_materials],faces=dm.get_triangle_count())
        note.write_text(json.dumps(entry,indent=2))
        u.log('RS_SAVED '+key)
        del pts,dm,donor,asset
        gc.collect()
if mode in ['save','large','compact']:produce()
if mode=='repair':
    # Keep the imported normal/UV split. Recompute tangents on the existing source
    # model using the engine's alternate orthogonal basis for the degenerate cases.
    jobs=json.loads((batch/'mesh_jobs.json').read_text())
    issues=(Path(os.environ['LOCK_PROJECT'])/'Work/ResonancePose_20261220/Game_R2/large.log').read_text('utf-8-sig',errors='ignore')
    for key,j in jobs.items():
        if not any('SM_R2_'+key+'_angled' in ln and any(v in ln for v in ('近零','退化','degenerate tangent','nearly zero')) for ln in issues.splitlines()):continue
        asset=load(j['package'])
        u.log('RS_TANGENTS '+key)
        config=SM_SUB.get_lod_build_settings(asset,0)
        for option,value in [('remove_degenerates',True),('recompute_tangents',True),('use_mikk_t_space',False),('use_high_precision_tangent_basis',True),('use_full_precision_u_vs',True)]:config.set_editor_property(option,value)
        SM_SUB.set_lod_build_settings(asset,0,config)
        if not E.save_loaded_asset(asset,False):raise RuntimeError('Could not save '+key)
        note=batch/'Release'/(key+'.json')
        entry=json.loads(note.read_text())
        entry['basis']='engine, high precision, cleaned degenerates'
        entry['lods']=SM_SUB.get_lod_count(asset)
        note.write_text(json.dumps(entry,indent=2))
        u.log('RS_REBUILT '+key)
    u.log('RS_TANGENT_DONE')

def authored_basis():
    import math
    def cross(a,b):
        return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
    def dot(a,b):return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
    def unit(v):
        d=dot(v,v)
        return tuple(i/math.sqrt(d) for i in v) if d>1.e-10 and math.isfinite(d) else None
    def arr(x):return [(v.x,v.y,v.z) for v in LU.convert_vector_list_to_array(x)]
    def norms(m):return arr(NRM.get_mesh_per_vertex_normals(m,False)[1])
    def frame(m):
        _,tx,ty,ok,gaps=NRM.get_mesh_per_vertex_tangents(m,False)
        if not ok or gaps:return None
        return arr(tx),arr(ty)
    def projected(t,n):
        p=dot(t,n)
        return unit(tuple(t[i]-p*n[i] for i in range(3)))
    jobs=json.loads((batch/'mesh_jobs.json').read_text())
    issues=(Path(os.environ['LOCK_PROJECT'])/'Work/ResonancePose_20261220/Game_R2/repair.log').read_text('utf-8-sig',errors='ignore')
    for key,j in jobs.items():
        if not any('SM_R2_'+key+'_angled' in line and any(t in line.lower() for t in ('近零','退化','degenerate tangent','nearly zero')) for line in issues.splitlines()):continue
        note=batch/'Release'/(key+'.json')
        entry=json.loads(note.read_text())
        if entry.get('basis')=='authored split tangent frame':continue
        u.log('RS_BASIS '+key)
        fn=src/(key+'.xyz')
        if hashlib.sha256(fn.read_bytes()).hexdigest()!=entry['signature']:raise RuntimeError('Vertex input changed')
        dm=read(load(j['mesh']))
        # Donor render vertices are already split at the UV and hard normal seams.
        # Derive the new tangent planes from those same seams, using the donor
        # direction only at vertices where UV gradients collapse.
        rest=norms(dm);donor=frame(dm)
        xyz=array.array('f');xyz.frombytes(fn.read_bytes())
        if len(xyz)!=3*len(rest) or dm.get_triangle_count()!=j['tri']:raise RuntimeError('Topology changed')
        pts=[u.Vector(x,y,z) for x,y,z in zip(xyz[0::3],xyz[1::3],xyz[2::3])]
        ED.set_all_mesh_vertex_positions(dm,LU.convert_array_to_vector_list(pts))
        NRM.recompute_normals(dm,u.GeometryScriptCalculateNormalsOptions())
        NRM.compute_tangents(dm,u.GeometryScriptTangentsOptions())
        normals=norms(dm);active=frame(dm)
        if not active:raise RuntimeError('No tangent overlays')
        xs,ys=[],[]
        fallback=0
        for i,v in enumerate(normals):
            n=unit(v) or unit(rest[i]) or (0.,0.,1.)
            x=projected(active[0][i],n)
            yref=active[1][i]
            if x is None:
                fallback+=1
                if donor:x=projected(donor[0][i],n)
                if x is None:x=unit(cross((1.,0.,0.) if abs(n[0])<.8 else (0.,1.,0.),n))
                if donor:yref=donor[1][i]
            y=unit(cross(n,x))
            if abs(dot(y,yref))<.0001 and donor:yref=donor[1][i]
            if dot(y,yref)<0.:y=tuple(-a for a in y)
            xs.append(u.Vector(*x));ys.append(u.Vector(*y))
        NRM.set_mesh_per_vertex_tangents(dm,LU.convert_array_to_vector_list(xs),LU.convert_array_to_vector_list(ys))
        asset=load(j['package'])
        opts=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=False,enable_recompute_normals=False,enable_recompute_tangents=False)
        _,status=AU.copy_mesh_to_static_mesh(dm,asset,opts,u.GeometryScriptMeshWriteLOD())
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Could not save tangents')
        if not E.save_loaded_asset(asset,False):raise RuntimeError('Failed to save '+key)
        entry.update(basis='authored split tangent frame',fallback_vertices=fallback,lods=SM_SUB.get_lod_count(asset),
                     materials=[s.material_interface.get_path_name() if s.material_interface else None for s in asset.static_materials])
        note.write_text(json.dumps(entry,indent=2))
        u.log('RS_BASIS_SAVED '+key+' '+str(fallback))
        del dm,rest,active,donor,pts,xs,ys,normals,asset
        gc.collect()
    u.log('RS_BASIS_DONE')
if mode=='basis':authored_basis()
