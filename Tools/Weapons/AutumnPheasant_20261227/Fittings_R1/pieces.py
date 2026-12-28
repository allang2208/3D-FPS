"""R6 mount masters with selectable in-project fit references."""
import bpy,bmesh,sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from metals import *
import metals as mt
from loc import *
from mathutils import Matrix,Vector
from math import pi
ORDER=['RD01','HX10','EOTH','PX20','KV','VX16','TX800','FL01','RL01','BL01']
railmap={}
def merge(parts,name,unwrap=True):
    sc=bpy.context.scene
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts:o.select_set(True)
    bpy.context.view_layer.objects.active=parts[0]
    bpy.ops.object.convert(target='MESH')
    if len(parts)>1:bpy.ops.object.join()
    ob=bpy.context.object;ob.name=name;ob.data.name=name
    if unwrap:
        # Uniform texel area across both faces of the mounts. The inlay remains geometry.
        ob.data.uv_layers.new(name='AP7 • Geometry')
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(57),island_margin=.0014,area_weight=.18,correct_aspect=False,scale_to_bounds=True)
        bpy.ops.object.mode_set(mode='OBJECT')
    ob.select_set(False)
    return ob
def pbr(mat,folder,prefix):
    if not folder.is_dir():return
    candidates=sorted(folder.glob(prefix+'_BaseColor*.png'))
    if not candidates:return
    mat.use_nodes=True;n=mat.node_tree.nodes;n.clear();w=mat.node_tree.links.new
    def node(k,x,y):s=n.new(k);s.location=(x,y);return s
    p=node('ShaderNodeBsdfPrincipled',250,120);out=node('ShaderNodeOutputMaterial',550,120)
    w(p.outputs[0],out.inputs[0])
    def tex(role,y):
        files=sorted(folder.glob(prefix+'_'+role+'*.png'))
        if not files:return
        s=node('ShaderNodeTexImage',-800,y)
        s.image=bpy.data.images.load(str(files[0]),check_existing=True)
        if role!='BaseColor':s.image.colorspace_settings.name='Non-Color'
        return s.outputs[0]
    w(tex('BaseColor',580),p.inputs['Base Color'])
    orm=tex('ORM',265)
    if orm:
        s=node('ShaderNodeSeparateColor',-370,180);w(orm,s.inputs[0])
        w(s.outputs[1],p.inputs['Roughness']);w(s.outputs[2],p.inputs['Metallic'])
    normal=tex('NormalDX',-15)
    if normal:
        a=node('ShaderNodeSeparateColor',-480,-60);w(normal,a.inputs[0])
        invert=node('ShaderNodeMath',-300,-230);invert.operation='SUBTRACT';invert.inputs[0].default_value=1.;w(a.outputs[1],invert.inputs[1])
        b=node('ShaderNodeCombineColor',-100,-90)
        w(a.outputs[0],b.inputs[0]);w(invert.outputs[0],b.inputs[1]);w(a.outputs[2],b.inputs[2])
        m=node('ShaderNodeNormalMap',70,-140);w(b.outputs[0],m.inputs['Color']);w(m.outputs[0],p.inputs['Normal'])
def lens(m):
    m.use_nodes=True;n=m.node_tree.nodes;n.clear();w=m.node_tree.links.new
    p=n.new('ShaderNodeBsdfPrincipled');o=n.new('ShaderNodeOutputMaterial')
    p.inputs['Base Color'].default_value=(.016,.066,.078,1)
    p.inputs['Metallic'].default_value=.58;p.inputs['Roughness'].default_value=.128
    p.inputs['Coat Weight'].default_value=.55;p.inputs['Coat Roughness'].default_value=.093
    p.location=(-460,0)
    trans=n.new('ShaderNodeBsdfTransparent');trans.location=(-420,-320)
    mix=n.new('ShaderNodeMixShader');mix.inputs[0].default_value=.39;mix.location=(-120,0)
    w(trans.outputs[0],mix.inputs[1]);w(p.outputs[0],mix.inputs[2]);w(mix.outputs[0],o.inputs[0])
def load(k):
    # KV is the saved source library that authored SM_KVScope_Common.
    orig=source(k)
    names=read(WORK/(k+'-components.json'))
    before=set(bpy.data.images)
    with bpy.data.libraries.load(str(orig),link=False) as (dat,objs):
        objs.objects=[n for n in names if n!='TXR_AdapterSwatch']
    out=list(objs.objects)
    for im in set(bpy.data.images)-before:
        if not im.packed_file and im.source=='FILE':
            p=Path(bpy.path.abspath(im.filepath,start=str(orig.parent)))
            if not p.exists():p=orig.parent/'Textures'/Path(im.filepath).name
            if not p.exists():p=orig.parent/'Textures'/im.name
            if k=='KV' and not p.exists():p=PROJ/'SourceAssets/SVCHReplacement20261018/Download/Extracted/Original/Native/KVInhibitor'/im.name
            if p.exists():im.filepath=str(p)
    for o in out:
        o.animation_data_clear()
        o.hide_viewport=False;o.hide_render=False
        mt.target.objects.link(o)
        if o.parent:
            M=o.matrix_world.copy();o.parent=None;o.matrix_world=M
        if k=='KV':
            for mat in o.data.materials:
                if 'lens' in mat.name: lens(mat)
        if k=='VX16':
            if 'ZoomRing' in o.name:o.location=(-.071,0,.04)
            for m in o.data.materials:
                if 'Glass' in m.name:lens(m)
                else:pbr(m,orig.parent/'Textures','T_VX16_'+('Tube' if 'Tube' in m.name else 'Mount'))
        if k=='TX800':
            if 'Housing' in o.name or 'Control' in o.name or 'Selector' in o.name:
                label='Housing' if 'Housing' in o.name else 'Controls'
                mat=bpy.data.materials.new('AP7 TX800 • '+label)
                pbr(mat,orig.parent/'Textures','T_TX800R_'+label)
                for i in range(len(o.data.materials)):o.data.materials[i]=mat
            else:
                for m in o.data.materials:lens(m)
        if k=='EOTH':
            for mat in o.data.materials:
                if 'Glass' in mat.name:lens(mat)
                elif 'Body' in mat.name or 'Mount' in mat.name:pbr(mat,orig.parent.parent/'Textures','T_'+mat.name)
    return out
def transform(o,M):
    # Keep original hard normals, UV sets, authored lenses and socket axes.
    mesh=o.data;mesh.transform(M@o.matrix_world);mesh.update()
    o.matrix_world=Matrix.Identity(4)
def dress(k,o):
    """Detach the donor shoe islands. Restore the plate's reading direction on the inverted prop."""
    me=o.data;P=[v.co.copy() for v in me.vertices]
    link=list(range(len(P)));at={}
    def root(i):
        while link[i]!=i:link[i]=link[link[i]];i=link[i]
        return i
    for v in me.vertices:
        identity=tuple(round(f,6) for f in v.co)
        if identity in at:link[root(v.index)]=root(at[identity])
        else:at[identity]=v.index
    for e in me.edges:link[root(e.vertices[1])]=root(e.vertices[0])
    parts={}
    for i,p in enumerate(P):parts.setdefault(root(i),[]).append(i)
    drop=set();turn=set()
    for ids in parts.values():
        lo,hi=[Vector([f(P[i][j] for i in ids) for j in range(3)]) for f in (min,max)]
        if lo.z < {'RL01':-.0175,'FL01':-.0174,'BL01':-.0179}[k] and hi.z<-.011:
            drop.update(ids)
        elif k in ['RL01','FL01'] and (lo.y>.012 or hi.y<-.012) and .018<hi.x-lo.x<.041 and hi.z-lo.z>.009 and lo.z>-.009 and hi.z<.009:
            for i in ids:
                P[i].x=lo.x+hi.x-P[i].x;P[i].z=lo.z+hi.z-P[i].z
                turn.add(i)
    ids=[i for i in range(len(P)) if i not in drop]
    remap={i:j for j,i in enumerate(ids)}
    faces=[p for p in me.polygons if p.vertices[0] not in drop]
    new=bpy.data.meshes.new(o.name+' • preserved housing')
    new.from_pydata([P[i] for i in ids],[],[[remap[i] for i in p.vertices] for p in faces])
    for mat in me.materials:new.materials.append(mat)
    for p,f in zip(faces,new.polygons):f.material_index=p.material_index;f.use_smooth=True
    loops=[i for f in faces for i in f.loop_indices]
    for layer in me.uv_layers:
        uv=new.uv_layers.new(name=layer.name)
        for j,i in enumerate(loops):uv.data[j].uv=layer.data[i].uv
    ns=[]
    for i in loops:
        n=me.corner_normals[i].vector.copy()
        if me.loops[i].vertex_index in turn:n.x=-n.x;n.z=-n.z
        ns.append(n)
    new.update();new.normals_split_custom_set(ns);o.data=new
def device(k):
    mt.target=collection('AP7 | '+k)
    obs=load(k)
    bpy.context.view_layer.update()
    s=U*(.001 if k in ('RD01','HX10','PX20') else 1.)
    rot=Matrix.Rotation(pi,4,'Z') if k in ['EOTH','VX16','TX800','KV'] else Matrix.Identity(4)
    flip=k in ['RL01','BL01','FL01']
    if flip:rot=Matrix.Rotation(pi,4,'X')
    x={'RD01':-55,'HX10':-69,'PX20':-84,'EOTH':-57,'VX16':-111,'TX800':-81,
       'KV':-106,'FL01':-270,'RL01':-267,'BL01':-272}[k]
    z=UP
    # Receiver-side envelope on presentation meshes. Flatten only the concealed
    # factory shoe under the reused prop, keep its optics and device housing.
    if flip:
        for ob in obs:dress(k,ob)
        depth={'RL01':17.10,'FL01':16.90,'BL01':17.40}[k]
        z=LOW-depth*U-4.65
    if k=='EOTH':z+=6.88*U
    if k=='KV':z+=6.82*U+3.35
    M=Matrix.Translation((A*x,0,A*z))@rot@Matrix.Scale(s,4)
    for ob in obs:
        transform(ob,M);ob['AP7_model']=k;ob['Source']=('SourceAssets/SVCHScopeUniversal20261019/Exports/SM_KVScope_Common.blend' if k=='KV' else SOURCES[k])
    sockets={}
    if k in ['RD01','HX10','PX20','RL01','BL01','FL01']:
        for row in read(WORK/(k+'.json'))['objects']:
            if row[0].startswith('SOCKET_'):sockets[row[0][7:]]=list(M@(Vector(row[3][0])*.001))
    if k in ['VX16','TX800','EOTH']:
        file=next((source(k).parent.parent if k=='EOTH' else source(k).parent).glob('*manifest.json'))
        def search(o):
            if isinstance(o,dict):
                if 'SightRear' in o and 'SightFront' in o:return o
                for v in o.values():
                    found=search(v)
                    if found:return found
            if isinstance(o,list):
                for v in o:
                    found=search(v)
                    if found:return found
        for name,rec in (search(read(file)) or {}).items():
            if isinstance(rec,dict):rec=rec.get('loc')
            if not isinstance(rec,list) or len(rec)!=3:continue
            sockets[name]=list(M@Vector((.01*rec[0],-.01*rec[1],.01*rec[2])))
    if k=='KV':
        for name,r in read(PROJ/'SourceAssets/SVCHScopeUniversal20261019/authoring.json')['meshes']['Common']['sockets'].items():sockets[name]=list(M@Vector((.01*r[0],-.01*r[1],.01*r[2])))
    railmap[k]=dict(transform=[list(r) for r in M],markers=sockets,source=('SourceAssets/SVCHScopeUniversal20261019/Exports/SM_KVScope_Common.blend' if k=='KV' else SOURCES[k]))
    made.clear()
    if flip:
        c=-267
        length={'RL01':44.,'FL01':37.,'BL01':40.}[k]
        slab(k+' • shoe',c-length/2,c+length/2,10.82,LOW-4.8,LOW+.02,'coal',.22,1.55)
        for sign in (-1,1):
            yz(k+' • cleat',c-length/2,c+length/2,[(sign*y,LOW+h) for y,h in [(8.32,-.3),(8.32,3.6),(7.35,4.43),(9.53,4.43),(10.82,3.06),(10.82,-.62)]],'coal',.138)
            for u in (-.31,.31):
                coin('Captive screw',(c+u*length,sign*10.74,LOW-.92),sign,2.25,.65,'edge')
                coin('Socket',(c+u*length,sign*11.37,LOW-.92),sign,1.17,.08,'black',.015,6)
            wire('Apron fillet',[(c-length*.43,sign*10.8,LOW-3.61),(c+length*.43,sign*10.8,LOW-3.61)],.13,'gold')
    elif k=='KV':
        slab('KV • cantilever',-182,-73,9.22,UP-.03,UP+3.4,'coal',.24,1.5)
        for left,right in [(-178,-155),(-123,-85)]:
            slab('KV • inset foot',left,right,6.6,UP+3.36,z+.18,'blue',.19,.82)
        for sign in [-1,1]:
            yz('KV • saddle',-134,-76,[(sign*y,UP+h) for y,h in [(8.34,-3.85),(8.34,.35),(5.6,1.03),(5.6,2.67),(10.64,2.67),(10.64,-2.5)]],'coal',.15)
            for x0 in (-127,-83):screw(x0,10.57,UP-.16,sign,1.74,.18)
    elif k=='EOTH':
        slab('EOTH • inset base',x-75,x+29,5.48,UP-.015,UP+3.9,'coal',.21)
        slab('EOTH • tail stop',x-67,x-40,6.34,UP+3.67,z+.025,'coal',.21)
        for q in [-1,1]:
            yz('EOTH • shoulder',x-29,x+24,[(q*y,UP+h) for y,h in [(8.4,-3.6),(8.4,.4),(5.25,1.1),(5.25,2.1),(10.4,2.1),(10.4,-2.2)]],'coal',.1)
    if made:obs.append(merge(list(made),'AP7 • '+k+' | saddle'))
    for socket,point in sockets.items():
        ob=bpy.data.objects.new(k+' | '+socket,None);mt.target.objects.link(ob)
        ob.empty_display_type='PLAIN_AXES';ob.empty_display_size=.002
        ob.location=point;ob.hide_set(True);obs.append(ob)
    return obs
def create(keys):
    g=build()
    groups={}
    for k,parts in g.items():
        groups[k]=[merge(parts,'AP7 • '+k)]
    for k in keys:groups[k]=device(k)
    return groups
def select(groups,keys):
    for k,obs in groups.items():
        for o in obs:
            o.hide_render=k not in keys
            if o.type=='MESH':o.hide_viewport=k not in keys
