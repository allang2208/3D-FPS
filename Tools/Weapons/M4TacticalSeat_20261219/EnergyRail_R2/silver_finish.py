"""Preview translation of the project's existing Energy UE colour/roughness recipe.
Image textures, UVs, normal map and metal separation come from the original gun."""
import bpy
def calibrate():
    m=bpy.data.materials['M_Preview_PBR']
    t=m.node_tree
    p=t.nodes.get('Principled BSDF')
    c=p.inputs['Base Color'].links[0].from_socket
    r=p.inputs['Roughness'].links[0].from_socket
    metal=p.inputs['Metallic'].links[0].from_socket
    def wire(a,b):
        if isinstance(a,(float,int)):
            if b.type=='RGBA':b.default_value=(a,a,a,1)
            else:b.default_value=a
        elif isinstance(a,tuple):b.default_value=(*a,1)
        else:t.links.new(a,b)
    def node(typ,pos):
        o=t.nodes.new(typ);o.location=pos;return o
    def calc(op,a,b,loc):
        o=node('ShaderNodeMath',loc);o.operation=op
        wire(a,o.inputs[0]);wire(b,o.inputs[1]);return o.outputs[0]
    def mix(op,f,a,b,loc):
        o=node('ShaderNodeMixRGB',loc);o.blend_type=op;o.use_clamp=True
        wire(f,o.inputs[0]);wire(a,o.inputs[1]);wire(b,o.inputs[2]);return o.outputs[0]
    def maprange(a,x0,x1,y0,y1,loc,smooth=False):
        o=node('ShaderNodeMapRange',loc)
        if smooth:o.interpolation_type='SMOOTHSTEP'
        o.clamp=True
        for idx,z in enumerate((a,x0,x1,y0,y1)):wire(z,o.inputs[idx])
        return o.outputs[0]
    for i,o in enumerate([o for o in t.nodes if o.bl_idname=='ShaderNodeTexImage']):
        o.location=(-2020,800-i*435)
    for o in list(t.nodes):
        if o.type=='NORMAL_MAP':o.location=(300,-570)
        elif o.type=='SEPARATE_COLOR':o.location=(-1674,0)
        elif o.type=='OUTPUT_MATERIAL':o.location=(1070,570)
    p.location=(702,570)
    ismetal=maprange(metal,.25,.75,0,1,(-1360,110),True)
    sep=node('ShaderNodeSeparateColor',(-1660,960));wire(c,sep.inputs[0])
    hue=calc('SUBTRACT',sep.outputs[0],sep.outputs[2],(-1420,1000))
    copper=calc('MULTIPLY',maprange(hue,0,1/3.6,0,1,(-1210,1060)),ismetal,(-933,976))
    gamma=node('ShaderNodeGamma',(-953,633));wire(c,gamma.inputs[0]);wire(.64,gamma.inputs[1])
    silver=mix('ADD',1,mix('MULTIPLY',1,gamma.outputs[0],.94,(-728,643)),.04,(-489,635))
    gamma2=node('ShaderNodeGamma',(-918,384));wire(c,gamma2.inputs[0]);wire(.80,gamma2.inputs[1])
    bronze=mix('MULTIPLY',1,gamma2.outputs[0],(1.16,1.02,.86),(-636,381))
    poly=mix('MULTIPLY',1,c,1.12,(-302,356))
    wire(mix('MIX',ismetal,poly,mix('MIX',copper,silver,bronze,(-210,622)),(124,575)),p.inputs['Base Color'])
    wire(calc('MULTIPLY',ismetal,calc('ADD',.86,calc('MULTIPLY',.06,copper,(-634,79)),(-391,56)),(23,23)),p.inputs['Metallic'])
    a=maprange(r,0,.18/.42,.26,.44,(-1137,-280))
    b=maprange(r,0,.16/.36,.22,.38,(-1137,-604))
    polyrough=maprange(r,.54,.92,.54,.92,(-722,-649))
    wire(mix('MIX',ismetal,polyrough,mix('MIX',copper,a,b,(-697,-302)),(-306,-292)),p.inputs['Roughness'])
    # The native normal texture in the authoring library is already OpenGL +Y.
    p.inputs['Normal'].links[0].from_node.inputs['Strength'].default_value=.85
    m.name='M_Preview_PBR | UE satin titanium'
