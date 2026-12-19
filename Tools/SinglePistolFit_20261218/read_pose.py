from pathlib import Path
import unreal as u,json,os
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name
out=job/('Revised' if (job/'changed.json').exists() else 'Baseline');out.mkdir(exist_ok=True)
G=u.GeometryScript_AssetUtils;B=u.GeometryScript_BoneWeights;Q=u.GeometryScript_MeshQueries;P=u.AnimPoseExtensions
def xyz(v):return [v.x,v.y,v.z]
def pack(t):return xyz(t.translation)+xyz(t.rotation)+[t.rotation.w]+xyz(t.scale3d)
def read(key,model,path,stem,side):
    asset=u.load_asset('/Game/Weapons/'+model)
    dm,status=G.copy_mesh_from_skeletal_mesh(asset,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
    _,bones=B.get_all_bones_info(dm)
    _,vectors,_=Q.get_all_vertex_positions(dm,False);positions=u.GeometryScript_List.convert_vector_list_to_array(vectors)
    _,indices,_=Q.get_all_triangle_indices(dm,False);triangles=u.GeometryScript_List.convert_triangle_list_to_array(indices)
    weights=[]
    for vi in range(len(positions)):
        _,bindings,valid=B.get_vertex_bone_weights(dm,vi)
        weights.append([[w.bone_index,w.weight] for w in bindings if w.weight>0])
    names=[str(b.name) for b in bones]
    info=dict(source=model,sk=asset.skeleton.get_path_name(),v=[xyz(v) for v in positions],f=[xyz(t) for t in triangles],w=weights,slots=[str(m.material_slot_name) for m in asset.materials],
        ids=[u.GeometryScript_Materials.get_triangle_material_id(dm,i)[0] for i in range(len(triangles))],
        names=names,parents=[b.parent_index for b in bones],ref=[pack(b.world_transform) for b in bones])
    (out/(key+'.json')).write_text(json.dumps(info,separators=(',',':')))
    opt=u.AnimPoseEvaluationOptions();opt.optional_skeletal_mesh=asset;opt.evaluation_type=u.AnimDataEvalType.COMPRESSED;opt.incorporate_root_motion_into_pose=False
    if hasattr(opt,'evaluate_curves'):opt.evaluate_curves=True
    samples={}
    roles=['idle','idle_empty','reload_empty','reload','fire','fire_last','sprint','equip_charge','equip_charge_empty','quickcombat','quickcombat_empty','sprint_empty']
    if side=='Single':roles+=['aim','aim_empty','inspect','inspect_empty','aim_fire','aim_fire_last']
    for role in roles:
        clip=u.load_asset('/Game/Weapons/'+path+'/Animations/A_'+stem+'_'+role)
        if clip is None:raise RuntimeError(role)
        length=clip.get_play_length()
        temp=[]
        for t in sorted(set([0.,length*.25,length*.5,length*.75,max(0.,length-.017)]+([.3,1.,1.4,1.96,2.17] if role=='reload_empty' else []))):
            pose=P.get_anim_pose_at_time(clip,t,opt)
            prefix=dict(N='N9Contact',O='N9Contact',V='PVRight',VL='PVLeft',NL='N9Left')[key]
            curves=[P.get_curve_weight(pose,prefix+'%02d'%i) for i in range(24)] if out.name=='Revised' else []
            if key=='VL' and out.name=='Revised':curves.append(P.get_curve_weight(pose,'PVLeftBind'))
            temp.append(dict(t=t,b=[pack(P.get_bone_pose(pose,n,u.AnimPoseSpaces.WORLD)) for n in names],c=curves))
        samples[role]=temp
    (out/(key+'_motion.json')).write_text(json.dumps(samples,separators=(',',':')))
    print('FIT_STAGE',key,asset.get_name(),len(positions),len(samples),flush=True)
for side in ['Single','Left']:
    for key,motion,mesh,stem in [('N','NightjarN9/R5' if side=='Single' else 'PistolFamily/R3/M1911','PistolFamily/R3/M1911/'+side+'/SK_N9_Manny','N9'),('V','PistolFamily/R3/PitViper2011','PitViper2011/Integrated20261002/Single/SK_PitViper2011_Manny','PitViper2011')]:
        read(key+('L' if side=='Left' else ''),mesh,motion+'/'+side,stem,side)
if out.name=='Baseline':read('O','NightjarN9/R5/Single/SK_N9_Manny','NightjarN9/R5/Single','N9','Single')
