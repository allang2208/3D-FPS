"""Recreate the editable FBX and UE source layers and exact material bindings inside the isolated workspace."""
from pathlib import Path
import ast,os,sys,hashlib,json,re,struct
import numpy as np
ROOT=Path.cwd().resolve()
LIB=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(LIB/'Round16'))
sys.path.insert(0,str(LIB/'WeaponCloseout'))
import mesh16,mesh_layers,bind_layers,blocks,channel_source,curve_product,package_info
IN=ROOT/'Inputs'
OUT=ROOT/'Products'
N='SK_HB_Crown_R3'
C='A_HB_FingerCurl_R3'
M='MI_HB_ArticulatedSkin_R3'
PARENT='MI_FleshHand_GreenSkin'
K='MO-RETIRE-HBTONE-R01'
def need(v,s):
    if not v:raise ValueError(s)
def i(b,p):return struct.unpack_from('<i',b,p)[0]
def digest(x):return hashlib.sha256(x).hexdigest()
def load(p):return json.loads(p.read_bytes())
def write(p,x):
    with p.open('x',encoding='utf8',newline='\n')as f:json.dump(x,f,ensure_ascii=False,sort_keys=True,indent=1)
def imports(b):
    names=bind_layers.names(b)
    p=bind_layers.val(b,52+20*i(b,48))[1]+20
    p=bind_layers.val(b,p)[1]+8
    ec,ep,ic,ip=struct.unpack_from('<4i',b,p)
    need(0<ic<2000 and ep-ip==40*ic,'unsupported import structure')
    rows={}
    for j in range(ic):
        m=struct.unpack_from('<10i',b,ip+j*40)
        rows[-1-j]=(names[m[2]],names[m[5]],m[4])
    return rows
def reference(b,index,cls):
    rows=imports(b);kind,obj,outer=rows[index]
    need(kind==cls and rows[outer][0]=='Package',(obj,kind,cls))
    return rows[outer][1]+'.'+obj
def slot(b,at):
    # Exactly one FSkeletalMaterial precedes this USkeletalMesh's reference rig.
    p=at-56
    need(i(b,p)==1 and i(b,p+4)<0 and b[p+8:p+16]==b[p+20:p+28],'slot layout')
    names=bind_layers.names(b)
    return names[i(b,p+8)],reference(b,i(b,p+4),'MaterialInstanceConstant')
def metadata(b,stem):
    s=stem.encode()+b'\0'
    e=i(b,44);p=b.rindex(struct.pack('<i',len(s))+s,0,e)+len(s)+4
    cls,p,_=bind_layers.val(b,p);n=i(b,p);p+=4;data={}
    need(cls.startswith('/Script/Engine.') and 0<n<1200,stem)
    for _ in range(n):
        key,p,_=bind_layers.val(b,p);v,p,_=bind_layers.val(b,p);need(key not in data,key)
        data[key]=v
    return cls,data
def fingerprint(b):
    # Used only by the separate retirement qualifier.
    start,bones,raw=bind_layers.skeleton(b)
    mat,owner=slot(b,start);cls,t=metadata(b,N)
    need(cls=='/Script/Engine.SkeletalMesh'and owner in t['Materials'],'material registry')
    return dict(slot=mat,owner=owner,bind=digest(raw),body=digest(b[i(b,44):]),body_bytes=len(b)-i(b,44),
        bones=len(bones),names=bind_layers.names(b),imports=imports(b),meta=t)
def evaluate_surface():
    # Read only the approved assignment function, and reconstruct the parameter table from its literal calls.
    tree=ast.parse((IN/'crown_surface.py').read_text(encoding='utf-8-sig'))
    fn,=[p for p in tree.body if isinstance(p,ast.FunctionDef)and p.name=='assign']
    tilt,=[ast.literal_eval(n.value)for n in fn.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)and n.targets[0].id=='tint']
    values={}
    for n in fn.body:
        if isinstance(n,ast.For)and any(isinstance(q,ast.Attribute)and q.attr=='set_material_instance_vector_parameter_value'for q in ast.walk(n)):
            for name in ast.literal_eval(n.iter):values[name]=[*tilt,1.]
    for call in ast.walk(fn):
        if not isinstance(call,ast.Call)or not isinstance(call.func,ast.Attribute):continue
        if call.func.attr=='set_material_instance_scalar_parameter_value':values[ast.literal_eval(call.args[1])]=[ast.literal_eval(call.args[2])]
    need(set(values)=={'SkinTint','ClothTint','NormalStrength','DrySpecular'},values)
    receipt=load(IN/'crown_surface.json')
    need(values['SkinTint']==values['ClothTint']==receipt['tint']+[1.]and values['NormalStrength']==[receipt['normal_strength']]and values['DrySpecular']==[receipt['dry_specular']],values)
    b=(IN/(M+'.uasset')).read_bytes()
    cls,t=metadata(b,M);names=bind_layers.names(b)
    need(cls=='/Script/Engine.MaterialInstanceConstant'and t['Parent'].split("'")[1]==receipt['parent'],M)
    tag=lambda n:struct.pack('<ii',names.index(n),0)
    def hit(x):
        return [m.start()for m in re.finditer(re.escape(x),b)if m.start()>=i(b,44)]
    p,=hit(tag('Parent')+tag('ObjectProperty'))
    need(reference(b,i(b,p+25),'MaterialInstanceConstant')==receipt['parent'],'parent reference')
    labels=hit(tag('Name')+tag('NameProperty'));params=hit(tag('ParameterValue'))
    need(len(labels)==len(params)==4,'parameter coverage')
    observed={}
    for j,q in zip(labels,params):
        label=names[i(b,j+25)]
        need(label in values and j+25<q,'unexpected parameter')
        count=len(values[label]);vec=count>1
        need(b[q+8:q+16]==tag('StructProperty'if vec else 'FloatProperty'),label)
        if vec:need(b[q+20:q+28]==tag('LinearColor'),label)
        start=q+(49 if vec else 25)
        raw=struct.pack('<'+str(count)+'f',*values[label])
        need(raw==b[start:start+4*count]and i(b,start-5)==len(raw),label)
        observed[label]=raw.hex()
    need(set(observed)==set(values),'parameter names')
    parent=IN/(PARENT+'.uasset')
    pcls,pt=package_info.tags(parent)
    need(pcls==cls and receipt['parent'].endswith('/'+PARENT+'.'+PARENT),'base material')
    data=dict(instance=receipt['instance'],parent=receipt['parent'],upstream=pt['Parent'],parameters=values,serialized_float32=observed)
    write(OUT/'Material.json',data)
    return receipt,data
def geometry(package,mesh,bones,slot_name):
    arrays,mats=mesh16.mesh(IN/(N+'.fbx'))
    xyz=arrays['/Vertices'].reshape(-1,3)*np.array([100.,-100.,100.])
    links=arrays['/PolygonVertexIndex'].copy();need(np.array_equal(np.flatnonzero(links<0),np.arange(2,len(links),3)),'non-triangle')
    links[links<0]^=-1;links=links.reshape(-1,3)
    uv=arrays['/LayerElementUV/UV'].reshape(-1,2)[arrays['/LayerElementUV/UVIndex']]
    uv[:,1]=1-uv[:,1]
    normals=arrays['/LayerElementNormal/Normals'].reshape(-1,3)[arrays['/LayerElementNormal/NormalsIndex']]*np.array([1.,-1.,1.])
    entry,=blocks.blocks(package);raw=b''.join(blocks.decode(package,entry))
    elements,layout=mesh_layers.parse(raw);stats=mesh_layers.geometry(elements)
    need(layout['names']['PolygonGroups__ImportedMaterialSlotName']==mats==[slot_name],mats)
    need(set(elements['Triangles__PolygonGroupIndex'].tolist())=={0},'material indices')
    tris=elements['Triangles__VertexInstanceIndex'];indices=elements['VertexInstances__VertexIndex'][tris]
    need(np.array_equal(indices,links)and len(tris)==int(mesh['Triangles']),'topology')
    error={}
    for label,author,source,tol in [('cm',xyz,elements['Vertices__Position'],1e-5),
        ('uv',uv,elements['VertexInstances__TextureCoordinate'][tris.ravel()],1e-6),
        ('normals',normals,elements['VertexInstances__Normal'][tris.ravel()],1e-6)]:
        need(author.shape==source.shape,label)
        error[label]=float(np.max(np.abs(author-source)));need(error[label]<=tol,error)
    row=elements['Vertices__SkinWeights__Rows'];attr=elements['Vertices__SkinWeights']
    ids=np.repeat(np.arange(len(row)),row[:,1])
    offset=row[:,0]-np.cumsum(row[:,1])+row[:,1]
    vals=attr[np.arange(len(ids))+offset[ids]]
    weight=vals&65535;bone=vals>>16
    need(len(xyz)==len(row)and np.all(np.bincount(ids,weights=weight,minlength=len(xyz))==65535)and np.max(bone)<len(bones),'weight indices')
    archive=OUT/'MeshDescription.npz'
    mesh_layers.pack(archive,elements)
    need(mesh_layers.rebuild(mesh_layers.hydrate(archive))==(digest(raw),len(raw)),'mesh reconstruction')
    # Independent, directly editable triangle and skin arrays in Unreal centimeters.
    fields=dict(positions_cm=xyz.astype('<f4'),triangles=links,loop_uv=uv.astype('<f4'),loop_normals=normals.astype('<f4'),
                skin_vertices=ids,bone_indices=bone,weight_u16=weight.astype('<u2'),slots=elements['Triangles__PolygonGroupIndex'])
    p=OUT/'Geometry.npz'
    with p.open('xb')as out:np.savez_compressed(out,**fields)
    with np.load(p,allow_pickle=False)as reopened:
        need(all(np.array_equal(reopened[k],v)for k,v in fields.items()),p)
    write(OUT/'MeshLayout.json',layout)
    return dict(**stats,source_bytes=len(raw),mesh_description=digest(raw),max_deviation=error)
def produce():
    raw,bindings=evaluate_surface()
    package=(IN/(N+'.uasset')).read_bytes()
    st,bones,b0=bind_layers.skeleton(package)
    sk=(IN/(N+'_Skeleton.uasset')).read_bytes()
    _,donor,b1=bind_layers.skeleton(sk)
    slot_name,mi=slot(package,st)
    need(mi==raw['instance']and raw['mesh'].endswith('/'+N+'.'+N),'slot binding')
    cls,mesh=metadata(package,N)
    need(cls=='/Script/Engine.SkeletalMesh'and mi in mesh['Materials']and int(mesh['Bones'])==len(bones),N)
    clip=(IN/(C+'.uasset')).read_bytes()
    a,meta=metadata(clip,C)
    need(a=='/Script/Engine.AnimSequence'and meta['Skeleton']==mesh['Skeleton']and meta['PreviewSkeletalMesh']==raw['mesh'],C)
    for n,m in [(N,mesh),(C,meta)]:
        imp,=json.loads(m['AssetImportData']);p=IN/(n+'.fbx')
        need(Path(imp['RelativeFilename']).name==p.name and hashlib.md5(p.read_bytes()).hexdigest()==imp['FileMD5'].lower(),n)
    geo=geometry(package,mesh,bones,slot_name)
    names=[q['key']for q in bones];keys=[q['key']for q in donor]
    need(len(set(names))==len(names)and set(names)==set(keys),'skeleton coverage')
    map_to_skel=[keys.index(n)for n in names]
    data=dict(ordered_mesh_bones=bones,ordered_skeleton_bones=donor,mesh_to_skeleton=map_to_skel)
    write(OUT/'Bind.json',data)
    reopened=load(OUT/'Bind.json')
    need(bind_layers.build(reopened['ordered_mesh_bones'])==b0 and bind_layers.build(reopened['ordered_skeleton_bones'])==b1,'bone roundtrip')
    segment,records=channel_source.parse(clip)
    x=curve_product.layers(segment,records)
    ix={n.casefold():j for j,n in enumerate(names)}
    order=[ix[s.removesuffix('_CONTROL').casefold()]for s in x['controls'].tolist()]
    need(len(set(order))==len(order)==len(bones),'bone mapping')
    path=OUT/'ControlRig.npz'
    with path.open('xb')as out:np.savez_compressed(out,**x)
    with np.load(path,allow_pickle=False)as z:need(curve_product.rebuild({n:z[n]for n in z.files})==segment,'curves')
    source=load(IN/'rig.json')
    need(source['crown']['bones']+1==len(bones)and source['crown']['skin_tris']==geo['triangles'],source['crown'])
    save=load(IN/'saved.json');t=save['clips']['grasp_crown_clip']
    need(save['complete']and save['crown']==raw['mesh']and save['finger_material']==raw['parent'],'expected first assignment')
    need(t['path'].endswith('/'+C+'.'+C)and t['path']in save['saved'] and raw['mesh']in save['saved'],'initial installation')
    need(int(meta['Number of Keys'])==172 and source['fps']==float(meta['Source Frame Rate'])==60 and abs(t['duration']-float(meta['SequenceLength']))<1e-6,C)
    lods=save['lods'][N]
    need(len(lods)==int(mesh['LODs']) and lods[0]['vertices']==int(mesh['Vertices'])and all(row['sections']==1 for row in lods),lods)
    installer=(IN/'install.py').read_text(encoding='utf-8-sig')
    special=(IN/'HandBrainSpecial.cpp').read_text(encoding='utf-8-sig')
    need(installer.index('slot.material_interface=skin')<installer.index('skin=crown_surface.assign(crown,dest)')<installer.index("'grasp_crown_mesh':crown"),'assignment precedence')
    need("('grasp_crown_clip','FingerCurl')"in installer and 'save(bp)'in installer,'crown installation')
    uses={k:next((j for j,v in enumerate(special.splitlines(),1)if k in v),0)for k in ('GraspCrown->SetSkeletalMeshAsset(GraspCrownMesh)','GraspCrown->PlayAnimation(GraspCrownClip','GraspCrown->SetPosition(HandBrainSpecial::ClipTime','/Game/Monsters/HandBrain/CombatR3/SK_HB_Crown_R3')}
    need(all(uses.values()),uses)
    write(OUT/'Crown.json',dict(package=raw['mesh'],slot=slot_name,material=bindings['instance'],base_material=bindings['parent'],bind='Bind.json',
        authoring='Geometry.npz',native='MeshDescription.npz',layout='MeshLayout.json',surface='Material.json',
        skeleton=mesh['Skeleton'],movement=t['path'],curve_file='ControlRig.npz',control_to_mesh=order,animation_duration_s=float(meta['SequenceLength']),
        saved_section_metadata=lods,initial_binding=save['finger_material'],consumers=uses))
    assembly=load(OUT/'Crown.json')
    need(load(OUT/assembly['surface'])['instance']==mi,'assembly')
    return dict(id=K,totals=dict(bones=len(bones),digit_joints=source['crown']['digit_joints'],triangles=geo['triangles'],vertices=geo['vertices'],
         influences=geo['influences'],controls=len(order),channels=len(x['channels']),key_values=len(x['values']),frames=int(meta['Number of Keys']),
         slots=1,material_parameters=len(bindings['parameters'])),mesh=geo,material=bindings,reference_pose=digest(b0),skeleton_pose=digest(b1),
         motion=digest(segment),consumer_lines=uses,component='HandBrain.GraspCrown',source='R3 source mesh, bind pose, normalized skin weights, editor control data and current slot override.',
         note='LOD1/2 counts are retained metadata. No engine package, derived LOD, gameplay or rendered output was rebuilt.',
         products={p.relative_to(ROOT).as_posix():digest(p.read_bytes())for p in sorted(OUT.iterdir())})
def main():
    seen=set()
    def guard(k,args):
        if k in ('socket.connect','os.system','subprocess.Popen'):raise PermissionError(k)
        if k=='ctypes.dlopen':
            path=Path(args[0]).resolve()
            need(path==Path(os.environ.get('FPSGAME_ENGINE_ROOT','E:/Program Files (x86)/UE_5.8/Engine'))/'Binaries/DotNET/CsvTools/runtimes/win-x64/native/oo2core.dll',path)
        if k!='open'or not isinstance(args[0],(bytes,str)):return
        p=Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(ROOT):seen.add(p.relative_to(ROOT).as_posix())
        elif not p.is_relative_to(Path(sys.base_prefix).resolve()):raise PermissionError(p)
    sys.addaudithook(guard)
    OUT.mkdir()
    write(ROOT/'result.json',produce())
    write(ROOT/'reads.json',sorted(seen))
if __name__=='__main__':main()
