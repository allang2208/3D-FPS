"""Reconstruct weapon-local mesh assemblies and attachment matrices offline in Blender 5.1."""
import bpy,os,sys,hashlib,json,math,copy
import numpy as np
from pathlib import Path
from mathutils import Matrix,Quaternion,Vector
ROOT=Path.cwd().resolve()
BIN=Path(bpy.app.binary_path).resolve().parent
sys.path.insert(0,str(ROOT));sys.dont_write_bytecode=True
from mesh16 import mesh
def load(n):return json.loads(Path(n).read_bytes())
def sha(p):
    with Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(n,a):
    with Path(n).open('x',encoding='utf8')as f:json.dump(a,f,ensure_ascii=False,sort_keys=True,indent=1)
def need(ok,name):
    if not ok:raise RuntimeError(str(name))
def sig(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
reads=set();denied=[]
def fence(ev,args):
    if ev in ('subprocess.Popen','socket.connect','os.system'):raise RuntimeError(ev)
    if ev=='open' and isinstance(args[0],(str,bytes)):
        q=Path(os.fsdecode(args[0])).resolve()
        if q.is_relative_to(ROOT):reads.add(q.relative_to(ROOT).as_posix())
        elif not q.is_relative_to(BIN):
            denied.append(str(q));raise PermissionError(str(q))
bpy.context.preferences.filepaths.save_version=0
bpy.context.preferences.filepaths.use_auto_save_temporary_files=False
if hasattr(bpy.context.preferences.filepaths,'file_preview_type'):bpy.context.preferences.filepaths.file_preview_type='NONE'
sys.addaudithook(fence)
doc=load('assembly-inputs.json')
for n,h in doc['hashes'].items():need(sha(n)==h,n)
uid=doc['weapon'];g=doc['code']
data=load(doc['modules'])
game=load(doc['items'])[uid]
bench=load(doc['gunsmith'])
need(uid==data['weapon']and any(x['id']==uid for x in bench['weapons']),uid)
need(data['drive_bone']=='WPN_root',data['drive_bone'])
slots=copy.deepcopy(data['slots'])
def fits(v):return not v.get('weapons')or uid in v['weapons']
catalog={};filtered=[]
for c in bench['columns']:
    k=c['key'];out=[]
    if fits(c):out.append('factory')
    for v in c['options']:
        if not fits(v):filtered.append([k,v['id']])
        else:out.append(v['id'])
    catalog[k]=out
profile=data['pommel_profile']
shared=load(doc['shared'])
for n,o in shared['options'].items():
    if not fits(o):
        slots['pommel'].pop(n,None)
        continue
    o=copy.deepcopy(o)
    for layer in (profile,profile['interfaces'].get(o['interface'],{})):
        for key in ['location_cm','rotation_deg','scale','adapter']:
            if key in layer:o[key]=layer[key]
    o.update(shared['finishes'].get(profile['finish'],{}).get(n,{}))
    slots['pommel'][n]=o
for k in ('blade_1','grip','guard','pommel'):
    need(set(catalog[k])<=set(slots[k]),[g,k,set(catalog[k])-set(slots[k])])
def quat(v):
    q=Quaternion((v[3],*v[:3]))
    need(abs(q.magnitude-1)<.005,v)
    q.normalize();return q
def aslist(m):return [list(row) for row in m]
def transform(spec,offset=None):
    # UE FRotator(Pitch,Yaw,Roll) as a vector-space rotation, authored in cm.
    p,y,r=[math.radians(x)for x in spec.get('rotation_deg',[0,0,0])]
    q=quat(spec['rotation_xyzw']) if 'rotation_xyzw'in spec else Quaternion((0,0,1),y)@Quaternion((0,1,0),-p)@Quaternion((1,0,0),-r)
    return Matrix.LocRotScale(Vector(spec.get('location_cm',[0,0,0]))+Vector(offset or [0,0,0]),q,Vector(spec.get('scale',[1,1,1])))
def fit(parts,mode):
    grip=slots['grip'][parts['grip']]
    layers=[data.get(mode,{}),grip.get(mode,{})]
    if mode=='hand_fit':layers.append(grip.get('hand_fit_by_blade',{}).get(parts['blade_1'],{}))
    layers.append(slots['guard'][parts['guard']].get(mode,{}))
    result={'digits':{},'right_offset_cm':[0,0,0],'left_offset_cm':[0,0,0]}
    for a in layers:
        for k,v in a.items():
            if k=='digits':result['digits'].update(v)
            else:result[k]=v
    for side in ('right','left'):
        q=quat(result.get(side+'_rotation',[0,0,0,1]))
        # The runtime pivots each hand on its own local Z. Store the exact rotation and translation separately.
        result[side+'_rotation_matrix']=aslist(q.to_matrix())
    result['finger_rotation_matrices']={k:aslist(quat(v).to_matrix())for k,v in result['digits'].items()}
    return result
digit=load(doc['idle_report'])[uid]
idle=data.get('idle_hand_fit',{})
for key in ('right_offset_cm','left_offset_cm'):need(digit[key]==idle.get(key,[0,0,0]),[g,key,digit, idle])
need(digit['digits_count']==len(idle.get('digits',{})),[g,'idle digit count'])
v5=load(doc['import_report'])
clock={v['tag']:{k:v[k]for k in ('standard','long_grip')}for v in v5['clips']}
need(len(clock)==7 and clock['Idle']['standard']['keys']==601 and clock['Inspect']['long_grip']['keys']==140,clock.keys())
def branch(grip):
    if grip=='pojun_longhaft':
        return 'PojunGrip::UsesHammerMotion'
    return slots['grip'][grip].get('animation_folder')or game['animation_folder']
branches={}
for grip in catalog['grip']:
    spec=slots['grip'][grip]
    offset=spec.get('pommel_offset_cm',[0,0,0])
    mount=transform(spec['bone_mount']if grip=='pojun_longhaft'else data['bone_mount'])
    branches[grip]=dict(branch=branch(grip),bone_mount=aslist(mount),pommel_offset_cm=offset,
        grip=spec['mesh'],strike_contacts_cm=spec.get('strike_contacts_cm',{}),tails={})
    for pm in catalog['pommel']:
        info=slots['pommel'][pm];tail={}
        for k,spec1 in [('pommel',info),('adapter',info.get('adapter')),('tassel',info.get('tassel'))]:
            if not spec1:continue
            loc=transform(spec1,offset)
            tail[k]=dict(mesh=spec1['mesh'],local=aslist(loc),bone=aslist(mount@loc),materials=spec1.get('materials',{}))
        branches[grip]['tails'][pm]=tail
    # Preserve the host-specific socket, its combat overrides and the distinct idle posture.
anchors={};geometry={};bindings=[]
for b in catalog['blade_1']:
    for gate in catalog['guard']:
        guard_spec=slots['guard'][gate];blade_spec=slots['blade_1'][b]
        geom=guard_spec.get('mesh_by_blade',{}).get(b,guard_spec['mesh'])
        for grip in catalog['grip']:
            parts={'blade_1':b,'grip':grip,'guard':gate}
            h={n:fit(parts,n)for n in ['hand_fit','idle_hand_fit']}
            k=sig(h);anchors[k]=h
            bindings.append({**parts,'pose':k,'guard_asset':geom,'motion':branch(grip),
                             'combo':blade_spec.get('combo_third_attack','ordinary'),'grip_source':'hammer'if grip=='pojun_longhaft'else 'sword'})
    geometry[b]=dict(mesh=blade_spec['mesh'],base=blade_spec.get('trace_base_cm',[0,0,3]),tip=blade_spec.get('trace_tip_cm',[0,0,80.6]),
                     visual=blade_spec.get('visual_tip_cm',blade_spec.get('trace_tip_cm',[0,0,80.6])))
need(len(bindings)==len(catalog['blade_1'])*len(catalog['guard'])*len(catalog['grip']),g)
save('assembly.json',dict(weapon=uid,interface=data['interface'],catalog=catalog,excluded=filtered,slots=slots,
                          grips=branches,grip_poses=anchors,blade_guard_grip=bindings,blades=geometry,clock=clock))
for default in list(bpy.data.objects):bpy.data.objects.remove(default,do_unlink=True)
for default in list(bpy.data.collections):bpy.data.collections.remove(default)
base=bpy.context.scene
base.name='Standard'
def attr(items,key,shape,kind):
    z=np.empty(len(items)*shape,dtype=kind)
    items.foreach_get(key,z)
    need(np.isfinite(z).all(),key)
    return z
def fingerprint(m):
    h=hashlib.sha256()
    for a in (attr(m.vertices,'co',3,'<f4'),attr(m.loops,'vertex_index',1,'<i4'),attr(m.polygons,'loop_start',1,'<i4'),attr(m.polygons,'material_index',1,'<i4')):
        h.update(a.tobytes())
    for uv in m.uv_layers:h.update(attr(uv.data,'uv',2,'<f4').tobytes())
    for c in m.color_attributes:h.update(attr(c.data,'color',4,'<f4').tobytes())
    for ma in m.materials:h.update(ma.name.encode()+b'\0')
    return h.hexdigest()
def recover(n,a):
    arrays,mats=mesh(Path(a['source']))
    xyz=arrays['/Vertices'].reshape(-1,3)*a['units_cm']*.01
    loops=arrays['/PolygonVertexIndex'].copy();ends=np.flatnonzero(loops<0);loops[ends]=-1-loops[ends]
    starts=np.r_[0,ends[:-1]+1].astype('<i4')
    need(len(ends)>0 and ends[-1]==len(loops)-1 and np.min(ends-starts)>=2 and np.min(loops)>=0 and np.max(loops)<len(xyz),n)
    mesh_name=a['mesh'].split('.')[-1]
    m=bpy.data.meshes.new(mesh_name)
    m.vertices.add(len(xyz));m.vertices.foreach_set('co',xyz.astype('<f4').ravel())
    m.loops.add(len(loops));m.loops.foreach_set('vertex_index',loops.astype('<i4'))
    m.polygons.add(len(starts));m.polygons.foreach_set('loop_start',starts)
    for slot in mats:m.materials.append(bpy.data.materials.get(slot)or bpy.data.materials.new(slot))
    mid=arrays['/LayerElementMaterial/Materials']
    if len(mid)==1:mid=np.repeat(mid,len(starts))
    need(len(mid)==len(starts) and mid.min()>=0 and mid.max()<len(mats),n)
    m.polygons.foreach_set('material_index',mid.astype('<i4'))
    m.polygons.foreach_set('use_smooth',np.ones(len(starts),dtype=bool))
    m.update(calc_edges=True)
    need(not m.validate(verbose=False,clean_customdata=False),n+' geometry invalid')
    for key in sorted(k for k in arrays if k.startswith('/LayerElementUV/UVIndex')):
        uv=arrays[key.replace('UVIndex','UV')].reshape(-1,2)[arrays[key]].astype('<f4').ravel()
        layer=m.uv_layers.new(name='UVMap'+key.split('UVIndex')[-1],do_init=False)
        layer.data.foreach_set('uv',uv)
        need(np.array_equal(uv,attr(layer.data,'uv',2,'<f4')),n)
    for key in sorted(k for k in arrays if k.startswith('/LayerElementColor/ColorIndex')):
        rgba=arrays[key.replace('ColorIndex','Colors')].reshape(-1,4)[arrays[key]].astype('<f4').ravel()
        layer=m.color_attributes.new(name='Color'+key.split('ColorIndex')[-1],type='FLOAT_COLOR',domain='CORNER')
        layer.data.foreach_set('color',rgba)
        need(np.array_equal(rgba,attr(layer.data,'color',4,'<f4')),n)
    norms=arrays['/LayerElementNormal/Normals'].reshape(-1,3)
    ni=arrays.get('/LayerElementNormal/NormalsIndex')
    if ni is not None:norms=norms[ni]
    need(len(norms)==len(loops) and np.isfinite(norms).all(),n)
    m.normals_split_custom_set(norms.tolist())
    m.update()
    need(np.array_equal(attr(m.loops,'vertex_index',1,'<i4'),loops),n)
    need(np.array_equal(attr(m.polygons,'loop_start',1,'<i4'),starts),n)
    need(np.array_equal(attr(m.polygons,'material_index',1,'<i4'),mid),n)
    need(np.array_equal(attr(m.vertices,'co',3,'<f4'),xyz.astype('<f4').ravel()),n)
    need(len(m.loop_triangles)==len(loops)-len(starts)*2,n)
    return m,dict(source=a['source'],mesh=a['mesh'],vertices=len(xyz),faces=len(starts),triangles=len(m.loop_triangles),
        positions_z_cm=[float(xyz[:,2].min()*100),float(xyz[:,2].max()*100)],uv=len(m.uv_layers),colors=len(m.color_attributes),materials=mats,sha256=fingerprint(m))
models={};details={}
for nm,t in doc['parts'].items():models[nm],details[nm]=recover(nm,t)
assemblies={}
for grip in ('factory','long_twohand','pojun_longhaft'):
    if grip not in branches:continue
    sc=base if grip=='factory' else bpy.data.scenes.new('LongGrip'if grip=='long_twohand'else'Pojun')
    sc['weapon']=uid
    sc['grip']=grip
    sc['bone_mount']=json.dumps(branches[grip]['bone_mount'])
    sc['animation']=branch(grip)
    sc.unit_settings.system='METRIC'
    positions={}
    for slot in ('blade_1','guard','grip','pommel'):
        choice=grip if slot=='grip' else 'factory'
        data1=slots[slot][choice]
        nm=grip if slot=='grip' and grip!='factory' else slot
        need(data1['mesh']==details[nm]['mesh'],[slot,choice,nm])
        matrix=transform(data1,branches[grip]['pommel_offset_cm'] if slot=='pommel'else None)
        need(all(abs(matrix[x][y]-int(x==y))<1e-6 for x in range(3) for y in range(3)),slot)
        o=bpy.data.objects.new(g+'_'+grip+'_'+slot,models[nm]);sc.collection.objects.link(o)
        o['slot']=slot;o['mesh_key']=nm;o['package']=data1['mesh'];o['host']=uid
        v=matrix.to_translation();o.location=(v.x/100,-v.y/100,v.z/100)
        positions[slot]=[z+v.z for z in details[nm]['positions_z_cm']]
    error=abs(positions['grip'][0]-positions['pommel'][1])
    need(error<.015,(g,grip,error,positions))
    assemblies[sc.name]=dict(grip=grip,z_cm=positions,tail_profile_error_cm=error)
out=ROOT/(g+'.blend')
need('FINISHED'in bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True),out)
need('FINISHED'in bpy.ops.wm.open_mainfile(filepath=str(out),load_ui=False,use_scripts=False),out)
need(set(assemblies)=={sc.name for sc in bpy.data.scenes},g)
for sc in bpy.data.scenes:
    need(len(sc.objects)==4,(sc.name,len(sc.objects)))
    for obj in sc.objects:
        nm=obj['mesh_key']
        need(fingerprint(obj.data)==details[nm]['sha256'],obj.name)
        need(abs(obj.location.z*100+details[nm]['positions_z_cm'][0]-assemblies[sc.name]['z_cm'][obj['slot']][0])<.0001,obj)
need(not denied,denied)
save('reads.json',dict(allowed=sorted(reads),denied=denied))
save('geometry.json',dict(meshes=details,scenes=assemblies))
save('result.json',dict(weapon=uid,assembly_sha256=sha('assembly.json'),geometry_sha256=sha('geometry.json'),catalog=catalog,excluded=len(filtered),
    unique_meshes=len(details),geometry=details,poses=len(anchors),mount_cases=len(bindings),tail_cases=sum(len(x['tails'])for x in branches.values()),
    branch_count=len(assemblies),assembly=assemblies,digits=digit['digits_count'],idle_offsets=[digit['right_offset_cm'],digit['left_offset_cm']]))
