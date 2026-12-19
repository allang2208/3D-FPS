"""Small local layer on the existing V9 atlas. Never edit the V9 source material on disk."""
import bpy,numpy as np
def apply_index(hands,work):
    mat=hands.data.materials[0]
    tree=mat.node_tree;link=tree.links.new
    bs=next(node for node in tree.nodes if node.type=='BSDF_PRINCIPLED')
    base=bs.inputs['Base Color'].links[0].from_socket
    norm=bs.inputs['Normal'].links[0].from_socket
    rough=bs.inputs['Roughness'].links[0].from_socket
    pixels=np.load(work/'Project/T_R10_IndexDetail.npz')['data']
    h,w=pixels.shape[:2]
    tex=bpy.data.images.new('T_R10_IndexDetail',w,h,alpha=False,float_buffer=False)
    tex.colorspace_settings.name='Non-Color'
    buf=np.ones((h,w,4),'f')
    buf[:,:,:3]=pixels*(1./255.)
    tex.pixels.foreach_set(buf.ravel())
    tex.update()
    tex.filepath_raw=str(work/'Project/T_R10_IndexDetail.png')
    tex.file_format='PNG';tex.save();tex.pack()
    tex.filepath='//T_R10_IndexDetail.png'
    bx,by=bs.location
    def node(kind,x,y,title):
        n=tree.nodes.new('ShaderNode'+kind);n.location=(bx+x,by+y);n.label=title;n.name='R10 '+title;return n
    img=node('TexImage',-1320,-1200,'Index • joint relief / creases / tint');img.image=tex;img.extension='EXTEND'
    part=node('SeparateColor',-1000,-1200,'Channels')
    link(img.outputs['Color'],part.inputs[0])
    bump=node('Bump',-300,-1200,'Fine folds')
    bump.inputs['Strength'].default_value=.75
    bump.inputs['Distance'].default_value=.055
    link(part.outputs[0],bump.inputs['Height']);link(norm,bump.inputs['Normal'])
    link(bump.outputs['Normal'],bs.inputs['Normal'])
    def tint(src,channel,col,x,name):
        mix=node('MixRGB',x,-920,name);mix.blend_type='MULTIPLY'
        link(channel,mix.inputs[0]);link(src,mix.inputs[1]);mix.inputs[2].default_value=(*col,1.)
        return mix.outputs[0]
    color=tint(base,part.outputs[2],(1.027,.939,.916),-710,'Knuckle blush')
    color=tint(color,part.outputs[1],(.76,.685,.642),-438,'Crease shadow')
    link(color,bs.inputs['Base Color'])
    md=node('Math',-365,-1500,'Micro roughness');md.operation='MULTIPLY_ADD'
    link(part.outputs[1],md.inputs[0]);md.inputs[1].default_value=.04;link(rough,md.inputs[2])
    link(md.outputs[0],bs.inputs['Roughness'])
    print('Packed local skin layer',tex.size[:],bool(tex.packed_file),flush=True)
