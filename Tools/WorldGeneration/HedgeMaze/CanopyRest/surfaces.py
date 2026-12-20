"""Meshy source cleanup and Blender material bindings for the four crown levels."""
from studio import *
def shader(name):
    m=bpy.data.materials.new(name);m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF')
    return m,b
class Graph:
    def __init__(self,m): self.t=m.node_tree;self.k=0
    def node(self,type,x=None,y=None):
        n=self.t.nodes.new('ShaderNode'+type)
        n.location=(x if x!=None else -1400+self.k%6*220,y if y!=None else -320*(self.k//6));self.k+=1
        return n
    def put(self,s,o):
        if isinstance(o,bpy.types.NodeSocket):self.t.links.new(o,s)
        else:s.default_value=o
    def math(self,kind,x,y=0):
        n=self.node('Math');n.operation=kind;self.put(n.inputs[0],x);self.put(n.inputs[1],y)
        return n.outputs[0]
    def mix(self,f,a,b,kind='MIX'):
        n=self.node('MixRGB');n.blend_type=kind
        for k,v in enumerate((f,a,b)):self.put(n.inputs[k],v)
        return n.outputs[0]
    def tex(self,path,non=False):
        n=self.node('TexImage');n.image=bpy.data.images.load(str(path),check_existing=True)
        if non:n.image.colorspace_settings.name='Non-Color'
        if path.name.endswith('BC.png'):n.image.alpha_mode='CHANNEL_PACKED'
        return n
    def link(self,b,k,x):self.put(b.inputs[k],x)
    def arrange(self):
        out=self.t.nodes.get('Material Output')
        depth={}
        def rec(n,d=0):
            if n in depth and d<=depth[n]:return
            depth[n]=d
            for i in n.inputs:
                for l in i.links:rec(l.from_node,d+1)
        rec(out)
        offsets={}
        for n,l in depth.items():
            n.location=(580-330*l,offsets.get(l,150))
            offsets[l]=n.location.y-(750 if n.type=='BSDF_PRINCIPLED' else 365)
def clean_body():
    ob=raw();mesh=ob.data
    # Identify islands by coincident positions across UV seams. Retain original loop UVs and normals.
    verts=np.empty(len(mesh.vertices)*3,'f')
    mesh.vertices.foreach_get('co',verts)
    xyz,vertex=np.unique(verts.reshape(-1,3),axis=0,return_inverse=True)
    vertex=vertex.reshape(-1)
    par=list(range(len(xyz)))
    def find(i):
        while i!=par[i]:par[i]=par[par[i]];i=par[i]
        return i
    for e in mesh.edges:
        a,b=e.vertices;par[find(vertex[a])]=find(vertex[b])
    group=np.array([find(i) for i in vertex]);counts=np.bincount(group)
    bm=bmesh.new();bm.from_mesh(mesh)
    drop=[v for v in bm.verts if group[v.index]!=int(counts.argmax())]
    bmesh.ops.delete(bm,geom=drop,context='VERTS')
    bm.to_mesh(mesh);bm.free();mesh.update()
    # Recover clearance where the truncated leader drooped between the bed and the player.
    for v in mesh.vertices:
        x,y,z=v.co
        if x>1.36 and z>1.148:
            f=min(1.,(x-1.36)/.75)
            v.co.z+=.78*f**1.12;v.co.y+=.16*f*f
        if 1.18<x<1.88 and 1.18<z<1.645:
            v.co.z+=min(.16,max(0.,(1.645-z)*1.75))*sin(pi*(x-1.18)/.70)**.72
    mesh.update()
    ob.name=mesh.name='SM_CR01_Heirloom'
    m=ob.data.materials[0];m.name='M_CR01_Stone_Bark_Brocade'
    g=Graph(m);b=next(n for n in g.t.nodes if n.type=='BSDF_PRINCIPLED')
    origt=b.inputs['Base Color'].links[0].from_socket
    # Distinguish the claret pile from the stone and the old gold trim in linear light.
    sep=g.node('SeparateColor');g.link(sep,0,origt)
    r,gr,bl=sep.outputs[:3]
    mask=g.math('SUBTRACT',r,g.math('MULTIPLY',gr,1.85))
    mask=g.math('MINIMUM',1.,g.math('MAXIMUM',0.,g.math('MULTIPLY',mask,33.)))
    # Bark tone mask: moss and brown bark above the headboard plus trunk and roots to the left.
    pos=g.node('TexCoord');split=g.node('SeparateXYZ');g.link(split,0,pos.outputs['Object'])
    xx,yy,zz=split.outputs[:3]
    def sat(v):return g.math('MINIMUM',1.,g.math('MAXIMUM',0.,v))
    left=sat(g.math('MULTIPLY',g.math('SUBTRACT',-1.48,xx),9.))
    top=sat(g.math('MULTIPLY',g.math('SUBTRACT',zz,1.46),6.))
    deep=sat(g.math('MULTIPLY',g.math('SUBTRACT',zz,.32),6.))
    bark=g.math('MULTIPLY',g.math('MAXIMUM',top,left),deep)
    col=g.mix(1.,origt,(.78,.81,.82,1),'MULTIPLY')
    col=g.mix(bark,col,(.54,.50,.47,1),'MULTIPLY')
    col=g.mix(mask,col,(.88,.65,.76,1),'MULTIPLY')
    # Suppress baked-in green flecks inside the brocade without changing the gilded edge.
    inner=sat(g.math('MULTIPLY',g.math('SUBTRACT',xx,.075),12))
    for limit in (g.math('SUBTRACT',1.37,xx),g.math('SUBTRACT',.775,g.math('ABSOLUTE',yy)),g.math('SUBTRACT',zz,.838),g.math('SUBTRACT',1.20,zz)):
        inner=g.math('MULTIPLY',inner,sat(g.math('MULTIPLY',limit,21)))
    fleck=sat(g.math('MULTIPLY',g.math('SUBTRACT',gr,g.math('MULTIPLY',r,.37)),32))
    # Correct the green cast along a few baked highlights without tinting ivory stone at the end volutes.
    green=sat(g.math('MULTIPLY',g.math('SUBTRACT',gr,g.math('MULTIPLY',bl,1.65)),10))
    slab=sat(g.math('MULTIPLY',g.math('SUBTRACT',zz,.91),25))
    upper=g.math('MULTIPLY',inner,g.math('MAXIMUM',green,slab))
    col=g.mix(g.math('MULTIPLY',upper,fleck),col,(.141,.014,.018,1))
    g.link(b,'Base Color',col)
    metal=b.inputs['Metallic'];rough=b.inputs['Roughness']
    if metal.is_linked:g.link(b,'Metallic',g.math('MULTIPLY',metal.links[0].from_socket,g.math('SUBTRACT',1.,mask)))
    if rough.is_linked:
        rough0=rough.links[0].from_socket
        g.link(b,'Roughness',g.math('MAXIMUM',g.math('ADD',.52,g.math('MULTIPLY',rough0,.29)),g.math('MULTIPLY',mask,.86)))
    else:g.link(b,'Roughness',.73)
    g.link(b,'Specular IOR Level',g.math('SUBTRACT',.30,g.math('MULTIPLY',mask,.16)))
    g.link(b,'Sheen Weight',g.math('MULTIPLY',mask,.135))
    g.link(b,'Sheen Roughness',.52)
    g.link(b,'Sheen Tint',(.37,.072,.044,1))
    if b.inputs['Normal'].is_linked:
        normal=b.inputs['Normal'].links[0].from_node
        if normal.type=='NORMAL_MAP':normal.inputs['Strength'].default_value=.78
    g.arrange()
    ob['original_triangle_count']=173701
    ob['removed_position_islands']=int((counts>0).sum()-1)
    ob['role']='Static hero. Original 4K base color, normal and MR. World pivot at bottom centre.'
    return ob
def leaf_mat(proxy=False):
    m,b=shader('M_CR01_SprayFar' if proxy else 'M_CR01_Oak')
    g=Graph(m)
    tex=g.tex(src/'Maps'/('T_CR_Spray_BC.png' if proxy else 'T_CR_Oak_BC.png'))
    attr=g.node('VertexColor');attr.layer_name='GardenTint'
    c=g.mix(1.,tex.outputs[0],attr.outputs[0],'MULTIPLY')
    c=g.mix(1.,c,(2.16,1.90,2.14,1),'MULTIPLY')
    g.link(b,'Base Color',c);g.link(b,'Specular IOR Level',.115)
    g.link(b,'Roughness',.627)
    transmit=g.node('BsdfTranslucent')
    g.link(transmit,0,g.mix(1.,c,(.77,.84,.70,1),'MULTIPLY'))
    add=g.node('AddShader')
    g.link(add,0,b.outputs[0]);g.link(add,1,transmit.outputs[0])
    if not proxy:
        normal=g.tex(src/'Maps/T_CR_Oak_NT.png',True)
        n=g.node('NormalMap');g.link(n,'Strength',.28);g.link(n,'Color',normal.outputs[0]);g.link(b,'Normal',n.outputs[0])
    mix=g.node('MixShader');g.link(mix,0,g.math('GREATER_THAN',tex.outputs['Alpha'],.44));g.link(mix,1,g.node('BsdfTransparent').outputs[0]);g.link(mix,2,add.outputs[0])
    g.link(g.t.nodes.get('Material Output'),'Surface',mix.outputs[0])
    g.arrange()
    return m
def wood_mat():
    m,b=shader('M_CR01_Twigs')
    g=Graph(m)
    uv=g.node('TexCoord')
    nn=g.node('TexNoise');g.link(nn,'Vector',uv.outputs['Object']);g.link(nn,'Scale',27.);g.link(nn,'Detail',4.)
    g.link(b,'Base Color',g.mix(nn.outputs[0],(.026,.018,.011,1),(.126,.089,.043,1)))
    bump=g.node('Bump');g.link(bump,'Strength',.43);g.link(bump,'Distance',.009);g.link(bump,'Height',nn.outputs[0]);g.link(b,'Normal',bump.outputs[0])
    g.link(b,'Roughness',.82);g.arrange()
    return m
