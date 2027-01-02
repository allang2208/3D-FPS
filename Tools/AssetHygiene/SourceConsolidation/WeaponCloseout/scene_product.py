"""Unreal editor mesh source to a standalone, offline Blender working scene.
Preserve original source coordinates in companion arrays. Never publishes into Content."""
import os,sys,json,hashlib,math,gc
from pathlib import Path
import bpy
from mathutils import Matrix,Quaternion,Vector
import numpy as np
base=Path(sys.argv[sys.argv.index('--')+1]).resolve()
app=Path(bpy.app.binary_path).parent.resolve()
seen=set()
def require(x,m):
    if not x:raise ValueError(m)
def audit(k,args):
    if k in ('subprocess.Popen','os.system','socket.connect'):raise RuntimeError(k)
    if k!='open'or not isinstance(args[0],(str,bytes)):return
    p=Path(os.fsdecode(args[0])).resolve()
    if p.is_relative_to(base):seen.add(p.relative_to(base).as_posix())
    elif not p.is_relative_to(app):raise PermissionError(p)
sys.addaudithook(audit)
def get(item):
    p=base/item['file']
    require(p.resolve()==p and p.is_relative_to(base),p)
    with p.open('rb')as f:require(hashlib.file_digest(f,'sha256').hexdigest()==item['sha256'],p)
    return p
def jsonfile(p):return json.loads(Path(p).read_bytes())
def write(p,d):
    with (base/p).open('x',encoding='utf8')as f:json.dump(d,f,sort_keys=True,ensure_ascii=False)
def attach(o):
    bpy.context.scene.collection.objects.link(o)
    return o
def skeleton(items):
    arm=bpy.data.armatures.new('Reference')
    obj=attach(bpy.data.objects.new('Armature',arm))
    arm.display_type='STICK';obj.show_in_front=False
    bpy.context.view_layer.objects.active=obj;obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    edit=[];matrices=[]
    axes=Matrix.Diagonal(Vector((1,-1,1,1)))
    for index,t in enumerate(items):
        i=t['parent'];x,y,z,w=t['xyzw']
        mat=Matrix.LocRotScale(Vector(t['cm'])*.01,Quaternion((w,x,y,z)),Vector(t['scale']))
        mat=axes@mat@axes
        if i>=0:mat=matrices[i]@mat
        matrices.append(mat)
        e=arm.edit_bones.new(t['key'])
        if i>=0:e.parent=edit[i]
        e.head=mat.translation;e.tail=e.head+Vector((0,.015,0))
        e.matrix=mat.normalized();e.length=.015
        e['UE_Index']=index;e['UE_Key']=t['key'];e['UE_Rotation_XYZW']=t['xyzw'];e['UE_Translation_cm']=t['cm'];e['UE_Scale']=t['scale']
        edit.append(e)
    bpy.ops.object.mode_set(mode='OBJECT')
    obj.select_set(False)
    require(len(arm.bones)==len(items),'reference count')
    return obj
def weights(ob,rig,a,keys):
    name='Vertices__SkinWeights'
    row=a[name+'__Rows'];attr=a[name]
    need=len(ob.data.vertices)
    require(len(row)==need,'skin shape')
    ids=np.repeat(np.arange(len(row)),row[:,1])
    offs=row[:,0]-np.cumsum(row[:,1],dtype='i8')+row[:,1]
    ix=np.arange(len(ids))+offs[ids];vals=attr[ix];w=np.bincount(ids,weights=vals&65535,minlength=need)
    require(int(max(vals>>16))<len(keys)and np.min(w)>0 and np.max(w)<=65550,(int(max(vals>>16)),len(keys),int(np.min(w)),int(np.max(w))))
    by_name={b['UE_Key']:b.name for b in rig.data.bones}
    groups=[ob.vertex_groups.new(name=by_name[k])for k in keys]
    order=np.argsort(vals);tmp=vals[order];names,first=np.unique(tmp,return_index=True);seq=ids[order].tolist();cuts=first.tolist()+[len(seq)]
    for j,v in enumerate(names.tolist()):
        if v&65535:groups[v>>16].add(seq[cuts[j]:cuts[j+1]],(v&65535)/65535.,'REPLACE')
    ob.parent=rig
    ob.modifiers.new('Skin','ARMATURE').object=rig
    return len(ids)
def set_data(values,k,x):
    flat=np.ascontiguousarray(x).ravel()
    values.foreach_set(k,flat)
def shape(o,p,a):
    ds=[s for s in a.files if s.startswith('Vertices__Morph-')]
    if ds:
        o.shape_key_add(name='Basis',from_mix=False)
        for key in ds:
            sk=o.shape_key_add(name=key.split('Morph-',1)[1],from_mix=False)
            co=p+a[key]*np.array([.01,-.01,.01],dtype='f4')
            set_data(sk.data,'co',co)
    return len(ds)
def attr(m,label,fmt,channel,data):
    a=m.attributes.new(name=label,type=fmt,domain='CORNER')
    set_data(a.data,channel,data)
def build(n,desc,d,arm,bones):
    k=d['index'];p=get(d);name='LOD'+str(k)
    with np.load(p,allow_pickle=False)as a:
        m=bpy.data.meshes.new(name)
        ob=attach(bpy.data.objects.new(name,m));ob['Package']=n;ob['MeshDescription']=d['source_sha256'];ob['Stream']=k
        ob.hide_render=bool(k);ob.hide_set(bool(k))
        axes=np.array([1,-1,1],dtype='f4')
        pos=a['Vertices__Position']*(axes*.01)
        vi=a['VertexInstances__VertexIndex'];rows=a['Triangles__VertexInstanceIndex']
        norm=a['VertexInstances__Normal']
        # Keep author normals and front faces in agreement under handedness conversion.
        sample=rows[::max(1,len(rows)//6000)]
        pts=pos[vi[sample]];face=np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0])
        score=np.sum(face*(norm[sample[:,0]]*axes),axis=1)
        flip=np.sum(score<0)>np.sum(score>0)
        if flip:rows=rows[:,[0,2,1]]
        loops=rows.reshape(-1);vid=vi[loops]
        m.vertices.add(len(pos));set_data(m.vertices,'co',pos)
        m.loops.add(len(vid));set_data(m.loops,'vertex_index',vid)
        m.polygons.add(len(rows));set_data(m.polygons,'loop_start',np.arange(len(rows),dtype='<i4')*3)
        m.update(calc_edges=True)
        require(len(m.polygons)==len(rows)and len(m.loops)==len(vid),name)
        matkey='PolygonGroups__ImportedMaterialSlotName'
        slots=d['names'][matkey];groups=d['counts']['PolygonGroups']
        if matkey+'__NameIndex'in a.files:slots=[slots[j]for j in a[matkey+'__NameIndex']]
        if len(slots)==1:slots=slots*groups
        require(len(slots)==groups,slots)
        for s in slots:
            material=bpy.data.materials.new(s or 'Unnamed');material['UE_Slot']=s
            m.materials.append(material)
        mats=a['Triangles__PolygonGroupIndex']
        require(0<=mats.min()and mats.max()<groups,(n,groups,mats.max()))
        set_data(m.polygons,'material_index',mats)
        for j,key in enumerate(q for q in a.files if q.startswith('VertexInstances__TextureCoordinate')):
            uv=a[key][loops];uv[:,1]=1-uv[:,1]
            layer=m.uv_layers.new(name='UV'+str(j),do_init=False)
            set_data(layer.uv,'vector',uv)
        attr(m,'UE_Normal','FLOAT_VECTOR','vector',norm[loops]*axes)
        attr(m,'UE_Tangent','FLOAT_VECTOR','vector',a['VertexInstances__Tangent'][loops]*axes)
        attr(m,'UE_BinormalSign','FLOAT','value',a['VertexInstances__BinormalSign'][loops])
        attr(m,'UE_Color','FLOAT_COLOR','color',a['VertexInstances__Color'][loops])
        if arm:
            names=d['names'].get('BonesElementName__Name')or [t['key']for t in bones]
            ob['Influences']=weights(ob,arm,a,names)
            ob['Morphs']=shape(ob,pos,a)
        m.update()
    return ob
def signature(ob):
    m=ob.data
    def sig(a,key,size,ty='f4'):
        x=np.empty(len(a)*size,dtype=ty);a.foreach_get(key,x)
        return hashlib.sha256(x).hexdigest()
    return dict(triangles=len(m.polygons),vertices=len(m.vertices),materials=[q['UE_Slot']for q in m.materials],morphs=(len(m.shape_keys.key_blocks)-1 if m.shape_keys else 0),
        groups=len(ob.vertex_groups),weights=ob.get('Influences',0),position=sig(m.vertices,'co',3),faces=sig(m.loops,'vertex_index',1,'i4'),slots=sig(m.polygons,'material_index',1,'i4'),
        colors=sig(m.attributes['UE_Color'].data,'color',4),normals=sig(m.attributes['UE_Normal'].data,'vector',3),uv=[sig(l.uv,'vector',2)for l in m.uv_layers])
def main():
    output=base/'Scenes';output.mkdir()
    result={}
    for n,item in jsonfile(base/'scenes.json').items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version=0
        arm=None;bones=None
        if 'bind'in item:
            bones=jsonfile(get(item['bind']))['bones']
            arm=skeleton(bones)
        stamps={}
        for part in item['parts']:
            ob=build(n,item,part,arm,bones);stamps[ob.name]=signature(ob)
        target=output/(item['key']+'.blend')
        require(not target.exists(),target)
        require('FINISHED'in bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True),n)
        require('FINISHED'in bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False,use_scripts=False),n)
        objects=bpy.context.scene.objects
        require(stamps=={o.name:signature(o)for o in objects if o.type=='MESH'},n)
        total=sum(len(o.data.bones)for o in objects if o.type=='ARMATURE')
        require(total==len(bones or []),n)
        result[n]=dict(parts=stamps,bones=total,scene=target.relative_to(base).as_posix())
        gc.collect()
    write('models.json',result);write('model-reads.json',sorted(seen))
main()
