"""A fixed local UV traversal, 12 linear steps followed by 4 interval halvings.
The complete PBR set consumes the same displaced coordinate. No world tiling."""
import bpy
from numbers import Real
def build(img):
    tree=bpy.data.node_groups.new('V3.2   /   Fixed engraving • 12 + 4','ShaderNodeTree')
    tree.interface.new_socket(name='UV',in_out='OUTPUT',socket_type='NodeSocketVector')
    tree.interface.new_socket(name='Occlusion',in_out='OUTPUT',socket_type='NodeSocketFloat')
    s=tree.interface.new_socket(name='Relief',in_out='INPUT',socket_type='NodeSocketFloat')
    s.min_value=0.;s.max_value=1.4;s.default_value=.87
    def node(t,x,y):
        n=tree.nodes.new(t);n.location=(x,y);return n
    def setv(src,dst):
        if isinstance(src,Real):dst.default_value=src
        elif isinstance(src,tuple):dst.default_value=src
        else:tree.links.new(src,dst)
    def math(kind,a,b,x,y):
        op=node('ShaderNodeMath',x,y);op.operation=kind;setv(a,op.inputs[0]);setv(b,op.inputs[1]);op.hide=True
        return op.outputs[0]
    def vmath(kind,a,b,x,y):
        n=node('ShaderNodeVectorMath',x,y);n.operation=kind;n.hide=True
        setv(a,n.inputs[0]);setv(b,n.inputs[3 if kind=='SCALE' else 1]);return n.outputs[1 if kind=='DOT_PRODUCT' else 0]
    def sample(at,x,y):
        n=node('ShaderNodeTexImage',x,y);n.hide=True;n.image=img;n.extension='EXTEND'
        n.interpolation='Linear';setv(at,n.inputs[0]);return n.outputs['Color']
    inp=node('NodeGroupInput',-1750,-150)
    uv=node('ShaderNodeUVMap',-1730,600);uv.uv_map='UV0';uv=uv.outputs[0]
    g=node('ShaderNodeNewGeometry',-1760,340)
    t=node('ShaderNodeTangent',-1770,-350);t.direction_type='UV_MAP';t.uv_map='UV0';t=t.outputs[0]
    normal=g.outputs['Normal'];eye=g.outputs['Incoming']
    bit=vmath('CROSS_PRODUCT',normal,t,-1510,-70)
    u=vmath('DOT_PRODUCT',t,eye,-1270,300)
    v=vmath('DOT_PRODUCT',bit,eye,-1270,170)
    dot=vmath('DOT_PRODUCT',normal,eye,-1270,50)
    vec=node('ShaderNodeCombineXYZ',-1020,285);setv(u,vec.inputs[0]);setv(v,vec.inputs[1])
    # Grazing-angle floor and far-field fade; an orthographic view uses the same surface reference.
    safe=math('MAXIMUM',dot,.34,-1050,0)
    dist=node('ShaderNodeCameraData',-1520,-280).outputs['View Distance']
    fade=math('SUBTRACT',3.5,dist,-1270,-190)
    gate=math('MINIMUM',math('MAXIMUM',fade,0,-1070,-190),1,-855,-190)
    strength=math('MULTIPLY',inp.outputs['Relief'],gate,-625,-260)
    depth=math('DIVIDE',math('MULTIPLY',strength,.00493,-430,-260),safe,-240,-210)
    ray=vmath('SCALE',vec.outputs[0],depth,-35,310)
    def address(d,x):
        k=math('SUBTRACT',.782,d,x,420)
        return vmath('ADD',uv,vmath('SCALE',ray,k,x+195,420),x+397,420)
    def before(d,x):
        h=sample(address(d,x),x+582,420)
        gap=math('SUBTRACT',1.,d,x+575,235)
        return math('LESS_THAN',h,gap,x+756,338)
    d=0.
    for i in range(12):
        x=250+1340*i
        advance=math('MULTIPLY',before(d,x),1./12,x+948,278)
        d=math('ADD',d,advance,x+1134,226)
    low=math('SUBTRACT',d,1./12,16320,200)
    for i in range(1,5):
        x=16600+1560*(i-1);half=1./(12*2**i)
        mid=math('ADD',low,half,x,155)
        low=math('ADD',low,math('MULTIPLY',before(mid,x+194),half,x+1140,275),x+1330,150)
    mid=math('ADD',low,.5/192,22920,150)
    coord=address(mid,23180)
    ref=sample(coord,23800,185)
    shade=0.
    for i,(du,dv) in enumerate([(.0012,.0007),(-.0011,.0011),(.0009,-.0010),(-.0015,-.0008)]):
        y=30-i*178
        c=vmath('ADD',coord,(du,dv,0.),23800,y)
        diff=math('SUBTRACT',sample(c,23990,y),ref,24175,y)
        shade=math('ADD',shade,math('MAXIMUM',diff,0.,24368,y),24565+i*190,y)
    factor=math('SUBTRACT',1,math('MULTIPLY',shade,.34,25410,-208),25600,-208)
    out=node('NodeGroupOutput',25830,380)
    setv(coord,out.inputs['UV']);setv(factor,out.inputs['Occlusion'])
    return tree
def connect(mat,root):
    tree=mat.node_tree;nodes=tree.nodes
    height=bpy.data.images.load(str(root/'Textures/Chase/AP_Chase_Height16_4K.png'))
    height.colorspace_settings.name='Non-Color'
    group=nodes.new('ShaderNodeGroup');group.node_tree=build(height)
    group.location=(-1410,280);group.width=268
    group.label='Locked UV   |   single height   |   12 + 4'
    for n in list(nodes):
        if n.type=='TEX_IMAGE':tree.links.new(group.outputs['UV'],n.inputs['Vector'])
    mul=next(n for n in nodes if n.type=='MIX_RGB')
    mul.inputs[0].default_value=.79
    shadow=nodes.new('ShaderNodeMath');shadow.operation='MULTIPLY';shadow.location=(-460,285)
    tree.links.new(mul.inputs[2].links[0].from_socket,shadow.inputs[0])
    tree.links.new(group.outputs['Occlusion'],shadow.inputs[1])
    tree.links.new(shadow.outputs[0],mul.inputs[2])
    nm=next(n for n in nodes if n.type=='NORMAL_MAP')
    nm.inputs['Strength'].default_value=.91
    return height
