"""R6 offline UE 5.8 writer. Uses the shipped SK as the donor, preserving arms, bones, sockets, modular slots and the discharge geometry."""
import array,json,hashlib,os,math
from pathlib import Path
import unreal as u
root=Path(os.environ['EA6_PROJECT']);src=Path(os.environ['EA6_SRC']);batch=Path(os.environ['EA6_BATCH'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(batch/'Stage').resolve():raise RuntimeError('Isolated R6 host required')
base='/Game/Weapons/M4/EnergyAccelerator_20261213'
asset=base+'/SK_M4_EnergyAccelerator_HK416'
folder=base+'/Game_R6'
packages=[]
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
L=u.MaterialEditingLibrary
def persist(o):
    if not E.save_loaded_asset(o,False):raise RuntimeError('Cannot save '+o.get_path_name())
    packages.append(o.get_path_name().split('.')[0])
    u.log('R6_SAVED '+packages[-1])
    return o
def wire(src, spin: str, dst, dpin: str):
    if not L.connect_material_expressions(src, spin, dst, dpin):
        raise RuntimeError(f"Failed wiring {src.get_name()}.{spin} -> {dst.get_name()}.{dpin}")


def pick(result, cls):
    return next(x for x in result if isinstance(x, cls)) if isinstance(result, tuple) else result


def ids(fn, *args):
    return LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList))


def check_ok(result, label):
    pins = [x for x in result if isinstance(x, u.GeometryScriptOutcomePins)] if isinstance(result, tuple) else []
    if pins and pins[0] != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"{label} failed: {pins}")


def get_or_create_mat(dest_dir: str, name: str) -> u.Material:
    pkg = f"{dest_dir}/{name}"
    if E.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        L.delete_all_material_expressions(mat)
    else:
        mat = A.create_asset(name, dest_dir, u.Material, u.MaterialFactoryNew())
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed to create material {pkg}")
    return mat



def make_custom_input(name: str):
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def make_custom_output(name: str, out_type=u.CustomMaterialOutputType.CMOT_FLOAT3):
    co = u.CustomOutput()
    co.set_editor_property("output_name", name)
    co.set_editor_property("output_type", out_type)
    return co



def tex(path,name,kind):
    item=u.AssetImportTask();item.filename=str(path);item.destination_name=name;item.destination_path=folder+'/Textures'
    item.automated=True;item.replace_existing=True;item.replace_existing_settings=True;item.save=False
    A.import_asset_tasks([item])
    t=u.load_asset(folder+'/Textures/'+name)
    if not t:raise RuntimeError('Texture import failed: '+name)
    t.set_editor_property('srgb',kind in ('BC','Light'))
    t.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,{'N_DX':'TC_NORMALMAP','ORM':'TC_MASKS','BC':'TC_BC7'}.get(kind,'TC_DEFAULT')))
    t.set_editor_property('lod_group',getattr(u.TextureGroup,{'N_DX':'TEXTUREGROUP_WEAPON_NORMAL_MAP','ORM':'TEXTUREGROUP_WEAPON_SPECULAR'}.get(kind,'TEXTUREGROUP_WEAPON')))
    t.set_editor_property('virtual_texture_streaming',False)
    t.set_editor_property('never_stream',False)
    t.set_editor_property('mip_gen_settings',u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    if kind=='N_DX':t.set_editor_property('flip_green_channel',False)
    if kind=='Light':t.set_editor_property('max_texture_size',512)
    persist(t)
    return t
def node(m,kind,x,y):return L.create_material_expression(m,getattr(u,'MaterialExpression'+kind),x,y)
def sample(m,t,sampler,x,y):
    n=node(m,'TextureSample',x,y);n.set_editor_property('texture',t)
    n.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+sampler))
    return n
def plug(n,k,pin=''):
    if not L.connect_material_property(n,pin,getattr(u.MaterialProperty,'MP_'+k)):raise RuntimeError('Material output '+k)
def material(name):
    m=get_or_create_mat(folder+'/Materials','M_EA6_'+name)
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property('used_with_skeletal_mesh',True)
    return m
def done(m):
    L.layout_material_expressions(m)
    L.recompile_material(m)
    return persist(m)
def skin(label):
    maps={}
    for kind in ('BC','ORM','N_DX'):
        name='T_EA6_'+label+'_'+kind
        maps[kind]=tex(src/'Textures'/(name+'.png'),name,kind)
    m=material(label)
    plug(sample(m,maps['BC'],'COLOR',-620,-434),'BASE_COLOR')
    orm=sample(m,maps['ORM'],'MASKS',-620,-122)
    plug(orm,'AMBIENT_OCCLUSION','R');plug(orm,'ROUGHNESS','G');plug(orm,'METALLIC','B')
    plug(sample(m,maps['N_DX'],'NORMAL',-620,240),'NORMAL')
    done(m)
core_code="""
float2 xy=UV0*2-1;
float r=length(xy);
float level=saturate(ChargeAlpha);
float hold=saturate(HoldCharge);
float surge=saturate(EnergySurge);
float ready=saturate(SemiAutoReady);
float drive=level*.54+hold*.81+surge*.5;
float rate=Time*(2.+level*4+hold*6);
float pulse=1+ready*.09*sin(rate*3.)+hold*.12*sin(rate*6.);
float boost=(1+level*1.60+hold*2.4+surge*1.8)*pulse*clamp(AdsDim,.32,1.25)*EyeInv;
float3 tint=float3(.004,.018,.028);
float3 light=float3(0,0,0);
if(UV1.x<.3){
    // Single opaque convex lens: aperture rings and radial diffuser behind the specular lobe.
    float theta=atan2(xy.y,xy.x);
    float spin=sin(3*theta+rate*2.3+r*9.);
    float centre=exp(-10.5*r*r);
    float corona=exp(-1800.*(r-.943)*(r-.943));
    float aperture=.17+.83*(1.-smoothstep(.48,.86,r));
    float lane=smoothstep(.685,.723,r)*(1.-smoothstep(.76,.80,r));
    float d=abs(frac(theta*3.81971863+.5)-.5);
    float shutter=lane*(1.-smoothstep(.15,.21,d));
    float stops=1.-.92*(1.-smoothstep(.015,.037,abs(r-.551)));
    stops*=1.-.83*(1.-smoothstep(.009,.024,abs(r-.821)));
    float3 blue=lerp(float3(.003,.081,.16),float3(.03,.52,.77),aperture);
    blue=lerp(blue,float3(.59,.98,1.),centre);
    light=(blue*(.21+aperture*.83+centre*.38)+float3(.005,.15,.21)*corona)*stops*(1.-shutter*.93);
    light*=1.+.16*drive*spin;
    tint+=float3(.025,.061,.08)*(1.-r*.65);
}else if(UV1.x<.65){
    float bands=abs(UV0.y*2.-1.);
    float diffuser=exp(-3.85*bands*bands)*(.91+.09*sin(UV0.x*980.177+drive*rate));
    float travelling=1.+.16*drive*sin(18.84955*UV0.x-rate*2.);
    light=float3(.118,.68,.87)*diffuser*travelling;
}else{
    float flow=sin(UV0.x*28.-rate*4.+sin(UV0.y*12.566));
    light=lerp(float3(.052,.58,.73),float3(.42,1.,1.),saturate(1.-FresIn))*(1.46+.14*flow);
}
EmissiveOut=lerp(light,light.bbb,saturate(drive*.48))*boost;
return tint;
"""
led_code="""
float power=saturate(ChargeAlpha)*1.65+saturate(HoldCharge)*2.05+saturate(EnergySurge)*1.40;
float pulse=1.+SemiAutoReady*.075*sin(Time*9.+UV1.x*3.1416);
EmissiveOut=lerp(Guide,Guide.bbb,saturate(power*.16))*(.93+power)*pulse*EyeInv;
return float3(.004,.009,.013);
"""
def optics(core,guide=None):
    m=material('Core' if core else 'Status')
    args=[]
    for j in [0,1]:
        n=node(m,'TextureCoordinate',-950,-280+j*86);n.set_editor_property('coordinate_index',j)
        if j or core:args.append(('UV'+str(j),n,''))
    args.append(('Time',node(m,'Time',-950,-50),''))
    names=['EnergySurge','ChargeAlpha','SemiAutoReady','HoldCharge']
    if core:
        names.append('AdsDim')
        n=node(m,'Fresnel',-950,-408);n.set_editor_property('exponent',2.0)
        args.append(('FresIn',n,''))
    else:args.append(('Guide',sample(m,guide,'COLOR',-1300,-240),'RGB'))
    for j,k in enumerate(names):
        p=node(m,'ScalarParameter',-950,56+107*j);p.set_editor_property('parameter_name',k)
        p.set_editor_property('default_value',1.0 if k=='AdsDim' else 0.0)
        args.append((k,p,''))
    e=node(m,'EyeAdaptationInverse',-1226,647)
    clip=node(m,'Clamp',-970,647);clip.set_editor_property('min_default',.45);clip.set_editor_property('max_default',2.20)
    wire(e,'',clip,'');args.append(('EyeInv',clip,''))
    h=node(m,'Custom',-409,-170)
    h.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
    h.set_editor_property('code',core_code if core else led_code)
    h.set_editor_property('inputs',[make_custom_input(k) for k,_,_ in args])
    h.set_editor_property('additional_outputs',[make_custom_output('EmissiveOut')])
    for k,n,pin in args:wire(n,pin,h,k)
    plug(h,'BASE_COLOR','return');plug(h,'EMISSIVE_COLOR','EmissiveOut')
    for i,(k,v) in enumerate([('ROUGHNESS',.162 if core else .21),('METALLIC',.107)]):
        n=node(m,'Constant',-356,214+i*125);n.set_editor_property('r',v);plug(n,k)
    return done(m)
def surface():
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.Texture 0')
    for k in ('Action','Front'):skin(k)
    e=tex(src/'Textures'/'T_EA6_Status.png','T_EA6_Status','Light')
    optics(True);optics(False,e)
    (batch/'surfaces.json').write_text(json.dumps(packages,indent=2))
if os.environ['EA6_MODE']=='surface':surface()


# Same GeometryScript wedge and bone encoding as the December production mesh.
AU = u.GeometryScript_AssetUtils
Q = u.GeometryScript_MeshQueries
LU = u.GeometryScript_List
ED = u.GeometryScript_MeshEdits
UVS = u.GeometryScript_UVs
NRM = u.GeometryScript_Normals
MATS = u.GeometryScript_Materials
BW = u.GeometryScript_BoneWeights
S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)



def append_bin_to_dm(dm, bin_path: Path, slot_idx: int, bone_weights_map=None, per_tri_mat=False, mat_id_remap=None):
    raw = bin_path.read_bytes()
    nl = raw.index(b"\n")
    head = json.loads(raw[:nl].decode("utf-8"))
    nv = int(head["vertices"])
    nt = int(head["triangles"])
    nuv = int(head.get("uv_sets", 1))
    has_per_tri_mat = bool(per_tri_mat or head.get("per_tri_mat", False))
    mv = memoryview(raw)[nl + 1:]
    off = 0

    def take(tp, count):
        nonlocal off
        a = array.array(tp)
        nb = count * a.itemsize
        a.frombytes(mv[off:off + nb])
        off += nb
        return a

    pos = take("f", nv * 3)
    tri = take("i", nt * 3)
    nrm = take("f", nt * 9)
    uvs = [take("f", nt * 6) for _ in range(nuv)]
    mat_ids = take("i", nt) if has_per_tri_mat else None

    # V6 Wedge-Split Vertex Construction:
    # Split vertices cleanly along UV seams & hard bevel creases (unique `(vi, nrm, uv0, uv1)` wedge)
    # while keeping smooth interior vertices welded -> 100% bit-exact split normals, ZERO cross-seam normal clobber!
    wedge_map = {}
    pos_list = []
    used_dir = set()
    tri_list = []
    split_tris = 0
    uv0_arr = uvs[0]
    uv1_arr = uvs[1] if nuv > 1 else None
    for ti in range(nt):
        oa, ob, oc = tri[ti * 3], tri[ti * 3 + 1], tri[ti * 3 + 2]
        if oa == ob or ob == oc or oc == oa:
            continue
        b9 = ti * 9
        b6 = ti * 6
        w_tri = []
        for ci, vi in enumerate((oa, ob, oc)):
            nx, ny, nz = nrm[b9 + ci * 3], nrm[b9 + ci * 3 + 1], nrm[b9 + ci * 3 + 2]
            u0, v0 = uv0_arr[b6 + ci * 2], uv0_arr[b6 + ci * 2 + 1]
            if uv1_arr is not None:
                u1, v1 = uv1_arr[b6 + ci * 2], uv1_arr[b6 + ci * 2 + 1]
                key = (vi, round(nx, 4), round(ny, 4), round(nz, 4), round(u0, 5), round(v0, 5), round(u1, 5), round(v1, 5))
            else:
                key = (vi, round(nx, 4), round(ny, 4), round(nz, 4), round(u0, 5), round(v0, 5))
            wi = wedge_map.get(key)
            if wi is None:
                wi = len(pos_list)
                wedge_map[key] = wi
                pos_list.append((pos[vi * 3], pos[vi * 3 + 1], pos[vi * 3 + 2]))
            w_tri.append(wi)
        a, b, c = w_tri[0], w_tri[1], w_tri[2]
        if a == b or b == c or c == a:
            continue
        if (a, b) in used_dir or (b, c) in used_dir or (c, a) in used_dir:
            na = len(pos_list); pos_list.append(pos_list[a])
            nb = len(pos_list); pos_list.append(pos_list[b])
            nc = len(pos_list); pos_list.append(pos_list[c])
            a, b, c = na, nb, nc
            split_tris += 1
        used_dir.add((a, b)); used_dir.add((b, c)); used_dir.add((c, a))
        tri_list.append((a, b, c, ti))
    u.log(f"WEDGE_SPLIT_LOAD: {bin_path.name} src_verts={nv} -> wedges={len(pos_list)} tris={len(tri_list)} manifold_splits={split_tris}")

    verts_in = LU.convert_array_to_vector_list([u.Vector(p[0], p[1], p[2]) for p in pos_list])
    v_ids = ids(ED.add_vertices_to_mesh, dm, verts_in, True)

    bname = head.get("bone")
    if bname and bone_weights_map is not None:
        bw_list = bone_weights_map[bname]
        for vid in v_ids:
            BW.set_vertex_bone_weights(dm, vid, bw_list)

    tris_in = LU.convert_array_to_triangle_list([
        u.IntVector(v_ids[a], v_ids[b], v_ids[c]) for (a, b, c, _) in tri_list
    ])
    t_ids = ids(ED.add_triangles_to_mesh, dm, tris_in, 0, True)
    if len(t_ids) != len(tri_list) or any(t < 0 for t in t_ids):
        raise RuntimeError(f"Append triangles failed on {bin_path.name}")

    for tid, (_, _, _, orig_i) in zip(t_ids, tri_list):
        if mat_ids is not None:
            raw_mid = int(mat_ids[orig_i])
            mid = int(mat_id_remap[raw_mid]) if mat_id_remap is not None else raw_mid
        else:
            mid = int(slot_idx)
        MATS.set_triangle_material_id(dm, tid, mid, True)
        b9 = orig_i * 9
        gn = u.GeometryScriptTriangle()
        gn.vector0 = u.Vector(nrm[b9], nrm[b9 + 1], nrm[b9 + 2])
        gn.vector1 = u.Vector(nrm[b9 + 3], nrm[b9 + 4], nrm[b9 + 5])
        gn.vector2 = u.Vector(nrm[b9 + 6], nrm[b9 + 7], nrm[b9 + 8])
        NRM.set_mesh_triangle_normals(dm, tid, gn, True)
        b6 = orig_i * 6
        for ch, ch_arr in enumerate(uvs):
            guv = u.GeometryScriptUVTriangle()
            guv.uv0 = u.Vector2D(ch_arr[b6], ch_arr[b6 + 1])
            guv.uv1 = u.Vector2D(ch_arr[b6 + 2], ch_arr[b6 + 3])
            guv.uv2 = u.Vector2D(ch_arr[b6 + 4], ch_arr[b6 + 5])
            UVS.set_mesh_triangle_u_vs(dm, ch, tid, guv, True)
    return len(tri_list)



def rig():
    sk=u.load_asset(asset)
    if not sk:raise RuntimeError('Missing energy SK in stage')
    src_sk=sk
    expected=['Flash_Hider_001','Grip_Default_001','Keymod_material_001','Body_001','Magazine_Light_001','Classic_Stock_001','MI_Manny_01','MI_Manny_02','M_M4Energy_PlasmaCore','M_M4Energy_ArcLightning','M_M4Energy_Accents','M_M4Energy_Hardware']
    new_slot_names=[str(m.material_slot_name) for m in sk.materials]
    if new_slot_names!=expected:raise RuntimeError('Source contract changed: '+str(new_slot_names))
    new_materials=[m.material_interface for m in sk.materials]
    bindings={3:'Action',8:'Core',10:'Status',11:'Front'}
    for index,tag in bindings.items():
        new_materials[index]=u.load_asset(folder+'/Materials/M_EA6_'+tag)
    if any(m is None for m in new_materials):raise RuntimeError('Unresolved material in staged skeleton '+str(new_materials))
    policy=u.load_asset(base+'/DA_M4Energy_LODSettings')
    if not policy:raise RuntimeError('Missing LOD policy')
    EXP_DIR=src/'Export'
    manifest={'body_parts':json.loads((EXP_DIR/'parts.json').read_text())}
    dm = u.DynamicMesh()
    check_ok(
        AU.copy_mesh_from_skeletal_mesh(
            src_sk, dm,
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
        ),
        "Read assembled Energy system LOD0",
    )


    UVS.set_num_uv_sets(dm, 2)

    bi_ret = BW.get_all_bones_info(dm)
    bones_arr = bi_ret[1] if isinstance(bi_ret, tuple) else bi_ret
    bone_name_to_idx = {str(b.name): int(b.index) for b in bones_arr}
    bone_weights_map = {}
    for bn in ("WPN_root",):
        bw = u.GeometryScriptBoneWeight()
        bw.bone_index = bone_name_to_idx[bn]
        bw.weight = 1.0
        bone_weights_map[bn] = [bw]


    # Use the shipped energy weapon as donor, retaining slots 0,1,2,4,5,6,7,9 including the original arc UV sets.
    replace_slot_indices=set(bindings)
    all_tids = ids(Q.get_all_triangle_i_ds, dm)
    to_delete = []
    preserved_factory_tris = 0
    arm_tri_count = 0
    for tid in all_tids:
        ret = MATS.get_triangle_material_id(dm, tid)
        mid = int(ret[0]) if isinstance(ret, tuple) else int(ret)
        if mid in replace_slot_indices:
            to_delete.append(tid)
        elif mid in (6, 7):
            arm_tri_count += 1
        else:
            preserved_factory_tris += 1
    ED.delete_triangles_from_mesh(dm, LU.convert_array_to_index_list(to_delete), True)
    u.log(f"FACTORY_PRESERVED: kept_gun_tris={preserved_factory_tris} arm_tris={arm_tri_count} deleted_replaced={len(to_delete)}")


    added_tris = 0
    for part in manifest["body_parts"]:
        if part.get("per_tri_mat", False):
            remap = [new_slot_names.index(sn) for sn in part["slots"]]
            nt = append_bin_to_dm(dm, EXP_DIR / part["file"], remap[0], bone_weights_map, per_tri_mat=True, mat_id_remap=remap)
            u.log(f"APPENDED_M4ENERGY: {part['name']} -> slots{remap} {part['slots']} ({nt} tris)")
        else:
            sidx = new_slot_names.index(part["slot"])
            nt = append_bin_to_dm(dm, EXP_DIR / part["file"], sidx, bone_weights_map)
            u.log(f"APPENDED_M4ENERGY: {part['name']} -> slot[{sidx}] {part['slot']} ({nt} tris)")
        added_tris += nt

    old_lods = int(S.get_lod_count(sk))
    if old_lods > 1:
        S.remove_lods(sk, list(range(old_lods - 1, 0, -1)))

    b0 = S.get_lod_build_settings(sk, 0)
    b0.set_editor_property("use_full_precision_u_vs", True)
    b0.set_editor_property("use_high_precision_tangent_basis", True)
    b0.set_editor_property("recompute_normals", False)
    b0.set_editor_property("recompute_tangents", True)
    try:
        b0.set_editor_property("compute_weighted_normals", False)
        b0.set_editor_property("remove_degenerates", True)
    except Exception:
        pass
    S.set_lod_build_settings(sk, 0, b0)

    copy_opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=new_materials,
        new_material_slot_names=new_slot_names,
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        enable_remove_degenerates=False,
        use_original_vertex_order=True,
    )
    check_ok(
        AU.copy_mesh_to_skeletal_mesh(dm, sk, copy_opts, u.GeometryScriptMeshWriteLOD(lod_index=0)),
        "Write SK_M4_EnergyAccelerator_HK416 LOD0",
    )

    lod_policy = policy
    sk.set_editor_property("lod_settings", lod_policy)
    if not S.regenerate_lod(sk, 4, True, False):
        raise RuntimeError("regenerate_lod(4) failed on SK_M4_EnergyAccelerator_HK416")
    # Ensure LOD0..LOD3 build settings keep high-precision normals/UVs & NEVER recompute normals!
    for li in range(int(S.get_lod_count(sk))):
        try:
            bli = S.get_lod_build_settings(sk, li)
            bli.set_editor_property("use_full_precision_u_vs", True)
            bli.set_editor_property("use_high_precision_tangent_basis", True)
            bli.set_editor_property("recompute_normals", False)
            bli.set_editor_property("recompute_tangents", True)
            bli.set_editor_property("remove_degenerates", True)
            S.set_lod_build_settings(sk, li, bli)
        except Exception as ex:
            u.log_warning(f"SK LOD{li} build settings note: {ex}")


    E.set_metadata_tag(sk,'M4EnergyRev','EnergyGame_R6__R5art')
    persist(sk)
    receipt={'slot_names':new_slot_names,'asset':asset,'package_files':packages,'input_parts':manifest['body_parts'],'kept_factory_and_arc':preserved_factory_tris,'kept_arm_triangles':arm_tri_count,'new_part_triangles':added_tris,'lod_count':int(S.get_lod_count(sk)),'policy':policy.get_path_name(),'bindings':bindings,'src':str(src)}
    (batch/'rig.json').write_text(json.dumps(receipt,indent=2))
    u.log('EA6_RIG_SAVED '+json.dumps(receipt))
if os.environ['EA6_MODE']=='rig':rig()
