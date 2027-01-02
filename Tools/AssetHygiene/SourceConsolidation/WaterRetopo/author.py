"""Generate four independent static LODs for the existing 22 cm bottle, without touching its reference master."""
from pathlib import Path
import sys, hashlib, json, math, gc
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
import bpy
import numpy as np

here=Path(__file__).resolve().parent
base=Path(sys.argv[sys.argv.index('--')+1]).absolute()
spec=json.loads((here/'production.json').read_bytes())
source=base/'Inputs'
dest=base/'Built'
def require(ok,msg):
    if not ok:raise RuntimeError(str(msg))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
for name,digest in spec['master'].items():
    require(sha(source/name)==digest,name)
require(sha(Path(bpy.app.binary_path))==spec['blender'],'Use approved Blender edition')
require(not dest.exists() and dest.resolve()==dest,'Fresh output required')
dest.mkdir()
fbx=dest/'FBX';fbx.mkdir()
scene_file=source/'MineralWater_Authored.blend'
bpy.ops.wm.open_mainfile(filepath=str(scene_file),load_ui=False,use_scripts=False)
bpy.context.preferences.filepaths.file_preview_type='NONE'
require(not bpy.data.libraries, 'External blend file')
scene=bpy.context.scene
assets={role:bpy.data.objects['SM_MineralWater_'+role]for role in spec['slots']}
materials={m.name:m for obj in assets.values() for m in obj.data.materials}
for key,obj in assets.items():
    require([m.name for m in obj.data.materials]==spec['slots'][key],key)
# The final, painted label was updated AFTER the original studio file was saved.
image=bpy.data.images.load(str(source/'T_MineralWater_Label.png'),check_existing=False)
tex=next(n for n in materials['Label'].node_tree.nodes if n.type=='TEX_IMAGE')
image.colorspace_settings.name=tex.image.colorspace_settings.name
image.pack()
image.filepath_raw='//T_MineralWater_Label.png'
tex.image=image
for photo in list(bpy.data.images):
    if photo.source=='FILE' and photo!=image and not photo.users:
        bpy.data.images.remove(photo,do_unlink=False)
bpy.context.view_layer.update()

class Surface:
    """Single connected part in locally scaled coordinates; never share a collapse across islands."""
    def __init__(self,p,faces,normals,texcoords):
        low=p.min(0);high=p.max(0)
        self.origin=(high+low)/2
        self.unit=max(high-low)/10.
        self.p=(p-self.origin)/self.unit
        self.f=faces
        self.normal=normals
        self.uv=texcoords
        self.tree=BVHTree.FromPolygons(self.p.tolist(),self.f.tolist(),all_triangles=True)

    def simplify(self,nfaces):
        if nfaces>=len(self.f):return self.p.copy(),self.f.copy()
        datablock=bpy.data.meshes.new('water_section')
        datablock.from_pydata(self.p.tolist(),[],self.f.tolist());datablock.update()
        tmp=bpy.data.objects.new('water_section',datablock)
        scene.collection.objects.link(tmp)
        d=tmp.modifiers.new('Per component surface error','DECIMATE')
        d.decimate_type='COLLAPSE';d.ratio=nfaces/len(self.f);d.use_collapse_triangulate=True
        if len(self.p)>10000:
            # Open mouth, wall seams and the rings on either side of the paper must not drift.
            edges=np.vstack([self.f[:,(0,1)],self.f[:,(1,2)],self.f[:,(2,0)]])
            unique,count=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
            fixed=np.unique(unique[count==1])
            freely=np.setdiff1d(np.arange(len(self.p)),fixed)
            mask=tmp.vertex_groups.new(name='Sidewalls')
            mask.add(freely.tolist(),1.,'REPLACE')
            d.vertex_group=mask.name
            d.vertex_group_factor=1.
        g=bpy.context.evaluated_depsgraph_get()
        evaluated=tmp.evaluated_get(g)
        out=evaluated.to_mesh()
        pos=np.empty(len(out.vertices)*3,dtype=np.float32);out.vertices.foreach_get('co',pos)
        pos=pos.reshape(-1,3).astype(np.float64)
        out.calc_loop_triangles()
        face=np.empty(len(out.loop_triangles)*3,np.int32)
        out.loop_triangles.foreach_get('vertices',face)
        face=face.reshape(-1,3)
        evaluated.to_mesh_clear()
        bpy.data.objects.remove(tmp,do_unlink=True);bpy.data.meshes.remove(datablock)
        # The original PET surface has thin, repeated ridges. Reproject before fitting
        # the envelope so one displaced crest cannot shrink the complete bottle.
        if len(self.p)>10000:
            projected=np.array([self.tree.find_nearest(p)[0][:] for p in pos])
            pos=pos*.55+projected*.45
            # Local clamping preserves the scale of the regular highlights on other rows.
            low=self.p.min(0);high=self.p.max(0)
            pos=np.clip(pos,low,high)
            for axis in range(3):
                pos[pos[:,axis].argmin(),axis]=low[axis]
                pos[pos[:,axis].argmax(),axis]=high[axis]
        else:
            pos=self.p.min(0)+(pos-pos.min(0))*(self.p.max(0)-self.p.min(0))/(pos.max(0)-pos.min(0))
        return pos,face

    def resample(self,goal,mat):
        pos,face=self.simplify(goal)
        current=BVHTree.FromPolygons(pos.tolist(),face.tolist(),all_triangles=True)
        # Both one-way distances are recorded in mm for production lineage.
        error=np.array([current.find_nearest(pt)[3] for pt in self.p])*1000*self.unit
        corner_normals=[];uvs=[]
        if goal>=len(self.f):
            corner_normals=self.normal.copy()
            uvs=self.uv.copy()
        else:
            # Sample on the matching source triangle. Its original split normals preserve fine highlights.
            near=[];rev=0.
            for v in pos:
                p,n,i,dist=self.tree.find_nearest(v)
                rev=max(rev,dist)
                a,b,c=[Vector(x) for x in self.p[self.f[i]]]
                n0,n1,n2=[Vector(n) for n in self.normal[i]]
                normal=barycentric_transform(p,a,b,c,n0,n1,n2)
                if normal.length<.01:normal=n
                uv=barycentric_transform(p,a,b,c,*[Vector((u,v,0))for u,v in self.uv[i]])
                near.append([*normal.normalized(),uv.x,uv.y])
            s=np.asarray(near)[face]
            corner_normals=s[:,:,:3]
            uvs=s[:,:,3:]
            error=np.append(error,rev*1000*self.unit)
        info={'surface':mat,'source':len(self.f),'triangles':len(face),'max_mm':float(error.max()),'p99_mm':float(np.quantile(error,.99))}
        return pos*self.unit+self.origin,face,corner_normals,uvs,mat,info

def split(obj):
    m=obj.data
    verts=np.array([v.co[:] for v in m.vertices])
    faces=np.array([f.vertices[:]for f in m.polygons])
    require(all(len(f.vertices)==3 for f in m.polygons),obj.name)
    normals=np.asarray([c.vector[:]for c in m.corner_normals]).reshape(-1,3,3)
    channels=np.array([v.uv[:]for v in m.uv_layers.active.data]).reshape(-1,3,2)
    section=np.array([f.material_index for f in m.polygons])
    links=[[] for _ in verts]
    for e in m.edges:
        a,b=e.vertices;links[a].append(b);links[b].append(a)
    group=np.full(len(verts),-1,np.int32)
    for start in range(len(verts)):
        if group[start]!=-1:continue
        ids=[start];group[start]=start
        for k in ids:
            for i in links[k]:
                if group[i]<0:group[i]=start;ids.append(i)
        vi=np.asarray(sorted(ids),np.int32)
        fi=np.flatnonzero(group[faces[:,0]]==start)
        remap=np.empty(len(verts),np.int32);remap[vi]=np.arange(len(vi))
        require(len(set(section[fi]))==1,'Cross-material island')
        yield Surface(verts[vi],remap[faces[fi]],normals[fi],channels[fi]),m.materials[section[fi[0]]].name

def liquid(segments,half):
    # The held shell keeps the original eleven levels for dynamic fill-height WPO.
    rings=[(.0035,.024),(.007,.0261),(.013,.0270),(.030,.0270),(.085,.0270),(.130,.0270),(.153,.0269),(.165,.0257),(.175,.0234),(.1835,.0202),(.184,.0200)]
    if half:rings=rings[:5]+[(.09375,.027)]
    vertices=[];normals=[];faces=[];uv=[]
    for j,(z,r) in enumerate(rings):
        for i in range(segments):
            angle=i*math.tau/segments
            vertices.append((r*math.cos(angle),r*math.sin(angle),z))
    def add(f,end=0):
        faces.append(f)
        vn=[];uvf=[]
        for v in f:
            j,i=divmod(v,segments);angle=i*math.tau/segments
            if end:vn.append([0,0,end])
            else:
                low=rings[max(0,j-1)];high=rings[min(len(rings)-1,j+1)]
                dz=high[0]-low[0];dr=high[1]-low[1]
                vn.append(Vector((math.cos(angle)*dz,math.sin(angle)*dz,-dr)).normalized()[:])
            uvf.append([i/segments,vertices[v][2]/.184])
        if not end and max(x[0] for x in uvf)-min(x[0] for x in uvf)>.5:
            for x in uvf:
                if x[0]<.5:x[0]+=1
        if end:uvf=[[.5+vertices[v][0]/.06,.5+vertices[v][1]/.06]for v in f]
        normals.append(vn);uv.append(uvf)
    for j in range(len(rings)-1):
        for i in range(segments):
            a=j*segments+i;b=j*segments+(i+1)%segments
            add((a,b,b+segments));add((a,b+segments,a+segments))
    top=(len(rings)-1)*segments
    for i in range(1,segments-1):
        add((0,i+1,i),-1);add((top,top+i,top+i+1),1)
    return np.array(vertices),np.array(faces),np.array(normals),np.array(uv),'Liquid',dict(triangles=len(faces),source=2108,surface='Liquid')

def assemble(role,parts,index):
    slots=spec['slots'][role]
    name='SM_MineralWater_'+role+('' if index==0 else '_LOD'+str(index))
    verts=[];faces=[];normals=[];uv=[];assign=[];details=[]
    for pos,tri,nor,uv0,mat,info in parts:
        faces.extend((tri+len(verts)).tolist());verts.extend(pos.tolist())
        normals.extend(nor.reshape(-1,3).tolist())
        uv.extend(uv0.reshape(-1,2).tolist())
        assign.extend([slots.index(mat)]*len(tri))
        details.append(info)
    low=np.array(verts).min(0);high=np.array(verts).max(0)
    original=np.array([v[:]for v in assets[role].bound_box])
    require(np.max(np.abs(original.min(0)-low))<.0000002 and np.max(np.abs(original.max(0)-high))<.0000002,(name,low,high))
    m=bpy.data.meshes.new(name)
    m.from_pydata(verts,[],faces)
    for slot in slots:m.materials.append(materials[slot])
    m.polygons.foreach_set('material_index',np.asarray(assign,np.int32))
    m.polygons.foreach_set('use_smooth',np.ones(len(faces),np.bool_))
    texture=m.uv_layers.new(name='UVMap')
    texture.data.foreach_set('uv',np.asarray(uv,dtype=np.float32).reshape(-1))
    m.update()
    require(all(np.isfinite(np.asarray(normals)).reshape(-1)),name+' normals')
    m.normals_split_custom_set(normals)
    obj=bpy.data.objects.new(name,m)
    collections[index].objects.link(obj)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    path=fbx/(name+'.fbx')
    require(not path.exists(),name)
    status=bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'MESH'},global_scale=1,
           apply_unit_scale=True,axis_forward='-Y',axis_up='Z',add_leaf_bones=False,mesh_smooth_type='FACE',
           use_mesh_modifiers=True,use_tspace=False,path_mode='STRIP',bake_anim=False)
    require('FINISHED'in status and path.is_file(),path)
    return dict(role=role,name=name,level=index,faces=len(faces),positions=len(verts),slots=slots,low_mm=list(low*1000),high_mm=list(high*1000),
                sections={s:assign.count(n) for n,s in enumerate(slots)},parts=details,sha256=sha(path))

sources={k:list(split(assets[k]))for k in ('Shell','Cap')}
require(len(sources['Shell'])==3 and len(sources['Cap'])==30,'Source changed')
for key,obj in assets.items():
    obj.name='REFERENCE_'+key
    obj.hide_render=True
    obj.hide_set(True)
collections=[]
data={r:[] for r in assets}
for i,level in enumerate(spec['levels']):
    collection=bpy.data.collections.new('MineralWater_LOD'+str(i))
    scene.collection.children.link(collection)
    collections.append(collection)
    groups={'Shell':[],'Cap':[]}
    for key in groups:
        for sourcePart,material in sources[key]:
            count=len(sourcePart.p)
            if material=='Label':
                n=len(sourcePart.f) # All original printed UV triangles remain in every tier.
            elif key=='Shell':
                n=level['lower' if count>25000 else 'shoulder']
            elif count==1922:
                n=level['small']
            else:
                n=int(len(sourcePart.f)*level['grip'])
            groups[key].append(sourcePart.resample(n,material))
    groups['Liquid']=[liquid(level['segments'],False)]
    groups['Full']=groups['Shell']+groups['Cap']+groups['Liquid']
    groups['Half']=groups['Shell']+[liquid(level['segments'],True)]+groups['Cap']
    for role,pieces in groups.items():
        record=assemble(role,pieces,i)
        data[role].append(record)
        if role in ('Shell','Cap','Liquid'):
            print('WATER',i,role,record['faces'],record['sections'],[round(k.get('max_mm',0),5)for k in record['parts'][:4]],flush=True)
    if i>0:collection.hide_viewport=True;collection.hide_render=True
    gc.collect()
for key,obj in assets.items():
    bpy.data.objects.remove(obj,do_unlink=True)
# A single editable scene exposes the four approved tiers. Hide the separate components by default.
for key in ('Shell','Cap','Liquid','Half'):
    obj=bpy.data.objects['SM_MineralWater_'+key];obj.hide_render=True;obj.hide_set(True)
bpy.ops.object.select_all(action='DESELECT')
obj=bpy.data.objects['SM_MineralWater_Full'];obj.select_set(True);bpy.context.view_layer.objects.active=obj
bpy.context.preferences.filepaths.save_version=0
scene_path=dest/'MineralWater_Game.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(scene_path),copy=True,relative_remap=False)
with (dest/'edition.json').open('x',encoding='utf8') as f:
    json.dump(dict(edition=spec['edition'],source=spec['master'],models=data,screens=spec['screens'],blendSHA=sha(scene_path),producer=sha(Path(__file__)),version=bpy.app.version_string),f,indent=2)
print('READY',str(dest))
