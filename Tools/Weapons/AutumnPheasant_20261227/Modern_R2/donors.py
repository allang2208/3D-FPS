"""Append the five current project masters. Use their rest transforms and original surface data."""
import bpy,sys,math,json,numpy as np
from mathutils import Vector,Matrix
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from settings import *
def pbr(label,base,normal,rough,metal=None,dx=False):
    m=bpy.data.materials.new('APX2 • '+label)
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    links=m.node_tree.links.new
    def node(k,x,y):
        a=m.node_tree.nodes.new('ShaderNode'+k);a.location=(x,y);return a
    def tex(p,t,lin=True):
        a=node('TexImage',-1110,t)
        a.image=bpy.data.images.load(str(p))
        if lin:a.image.colorspace_settings.name='Non-Color'
        a.image.pack()
        return a.outputs[0]
    links(tex(base,420,False),bs.inputs['Base Color'])
    if metal:
        links(tex(rough,60),bs.inputs['Roughness']);links(tex(metal,-230),bs.inputs['Metallic'])
    else:
        rm=node('SeparateColor',-580,0);links(tex(rough,60),rm.inputs[0])
        links(rm.outputs[1],bs.inputs['Roughness']);links(rm.outputs[2],bs.inputs['Metallic'])
    src=tex(normal,-547)
    if dx:
        sep=node('SeparateColor',-775,-555);links(src,sep.inputs[0])
        flip=node('Math',-592,-670);flip.operation='SUBTRACT';flip.inputs[0].default_value=1
        links(sep.outputs[1],flip.inputs[1]);combine=node('CombineColor',-400,-505)
        for i in (0,1,2):links(flip.outputs[0] if i==1 else sep.outputs[i],combine.inputs[i])
        src=combine.outputs[0]
    n=node('NormalMap',-201,-380);n.inputs['Strength'].default_value=.72;links(src,n.inputs['Color']);links(n.outputs[0],bs.inputs['Normal'])
    return m
def read_objects(i):
    src=SOURCES[i]
    with bpy.data.libraries.load(str(src),link=False) as (a,b):
        names=list(a.objects)
        if i==1:names=[n for n in names if n.startswith('SKT_')]
        if i in (2,3):names=[('SM_CoreStock' if i==2 else 'SM_PerformanceStock'),'StockSocketTransition']
        if i==4:names=['SM_VKT68S_TacticalTelescopic']
        b.objects=names
    return [o for o in b.objects if o and o.type=='MESH']

def extract(i,collection,steel):
    obs=read_objects(i)
    for o in obs:
        collection.objects.link(o)
        o.hide_set(False);o.hide_render=False;o.hide_viewport=False
    bpy.context.view_layer.update()
    if i==1:
        # SkeletonFamily R3 native authoring basis.
        B=Matrix(((0,1,0,-.065),(-1,0,0,.000688),(0,0,1,-.0615),(0,0,0,1)))
        mats={}
        for ob in obs:
            for m in ob.data.materials:
                if m and m.use_nodes:
                    for nd in m.node_tree.nodes:
                        if nd.type=='TEX_IMAGE' and nd.image and not nd.image.packed_file:
                            nd.image.filepath=str(SK/'PBR'/Path(nd.image.filepath).name);nd.image.reload();nd.image.pack()
    elif i in (2,3):
        # Undo the archived Super90 placement. Exclude its neck and shaft but keep each fitted mouth.
        report=json.loads((S90/'models.json').read_text(encoding='utf8'))['parts'][OPTIONS[i]]
        B=Matrix(report['rigid_transform']).inverted()
        td=CORE/'Meshy0914005605'/'Textures' if i==2 else QR/'Textures'
        coat=pbr(OPTIONS[i],td/'BaseColor.png',td/'Normal.png',td/'Roughness.png',td/'Metallic.png')
        for o in obs:
            is_end=o.name.startswith('StockSocketTransition')
            o.data.materials.clear();o.data.materials.append(steel if is_end else coat)
            o.data.polygons.foreach_set('material_index',np.zeros(len(o.data.polygons),np.int32))
            o.data.uv_layers.active_index=0;o.data.uv_layers[0].active_render=True
    elif i==4:
        B=Matrix.Identity(4)
        files=[VKT/'Textures'/('T_VKT68S_'+k+'_4K.png') for k in ('BaseColor','NormalDX','ORM')]
        coat=pbr('VKT-68S',*files,dx=True)
        for o in obs:
            o.data.materials.clear();o.data.materials.append(coat)
            o.data.polygons.foreach_set('material_index',np.zeros(len(o.data.polygons),np.int32))
    else:
        # The V5 file already includes its published artistic scale.
        B=Matrix.Diagonal((-1.,-1.,1.,1.))
        B.translation.z=.003
        for ob in obs:
            for mat in ob.data.materials:
                if mat and mat.use_nodes:
                    for nd in mat.node_tree.nodes:
                        if nd.type=='TEX_IMAGE' and nd.image and not nd.image.packed_file:
                            nd.image.filepath=str(V5/'Textures'/(nd.image.name.split('.')[0]+'.png'));nd.image.reload();nd.image.pack()
    vv=[];tris=0
    for ob in obs:
        xyz=np.empty(len(ob.data.vertices)*3,'f');ob.data.vertices.foreach_get('co',xyz)
        A=np.array(B@ob.matrix_world)
        p=(xyz.reshape(-1,3)@A[:3,:3].T+A[:3,3])*1000
        vv.append(p)
        tris+=len(ob.data.loop_triangles)
        ob['stock.variant']=OPTIONS[i]
    pts=np.vstack(vv)
    # Use the existing master-to-game artwork scale once, with no per-option size tweaks.
    theta=math.radians([0,5.25,4.6,4.5,4.8,5.0][i])
    c,s=math.cos(theta),math.sin(theta)
    datum=45.0
    anchor=232.
    back=505.0
    reach=SCALE*(pts[:,0]*c+pts[:,2]*s).max()
    start=SCALE*pts[:,0].min()
    run=max((back-anchor-reach)/c,4-start)
    pivot=Vector((anchor+run*c,0,datum-run*s))
    m=Matrix.Translation(pivot*.001)@Matrix.Rotation(theta,4,'Y')@Matrix.Scale(SCALE,4)@B
    transforms=[m@o.matrix_world for o in obs]
    for ob,T in zip(obs,transforms):
        ob.parent=None;ob.matrix_world=T
        ob.name=f'{i:02d} / '+ob.name
    return dict(id=OPTIONS[i],title=TITLES[i],file=str(SOURCES[i]),pieces=len(obs),triangles=tris,transform=[list(row) for row in m],projection=run+start,
                origin=[anchor,0,datum],angle=theta,furthest=pivot.x+reach,art_scalar=SCALE)
