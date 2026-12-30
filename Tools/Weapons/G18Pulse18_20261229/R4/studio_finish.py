"""Cycles close-focus finish. Retains the same 4K atlas, changing reflectance and micro-normals only."""
import bpy,math
from mathutils import Vector
def layer(sc):
    base=next(o.data.materials[0] for o in sc.objects if o.type=='MESH' and o.get('finish')=='slate')
    instances={}
    for o in list(sc.objects):
        if o.type!='MESH' or not o.get('module'):continue
        f=o.get('finish')
        if f=='glass' or o['module']=='05_Irons':continue
        if f in ('prism','vapor','lensdot','blackglass','led','light','ruby'):label='Optics'
        elif f in ('elastomer',):label='Overmould'
        elif f in ('pad','graphite','core','shadow','cut','cast','void','gasket','pit'):label='Polymer'
        elif f in ('slate','beadblast','WornPVD','tempered','signal','amber','gold'):label='Enamel'
        elif f in ('gunmetal','fog','crown','steel','black','shadowsteel','pillar'):label='Satin'
        else:label='Machined'
        if label in instances:
            o.data.materials[0]=instances[label];continue
        mat=base.copy();mat.name='P18_Close_'+label;instances[label]=mat;o.data.materials[0]=mat
        nt=mat.node_tree;bs=nt.nodes.get('Principled BSDF');link=nt.links.new
        def new(typ,name,x,y):
            n=nt.nodes.new('ShaderNode'+typ);n.name=n.label=name;n.location=(x,y);return n
        def mathn(op,A,B,x,y):
            n=new('Math',op,x,y);n.operation=op
            for i,v in enumerate([A,B]):
                if isinstance(v,(float,int)):n.inputs[i].default_value=v
                else:link(v,n.inputs[i])
            return n.outputs[0]
        if label=='Optics':
            bs.inputs['Coat Weight'].default_value=.35
            bs.inputs['Coat Roughness'].default_value=.085
            continue
        bs.location=(1500,180);nt.nodes.get('Material Output').location=(1870,200)
        # Object-space etched finish. Banding runs with the long axis even across UV seams.
        co=new('TexCoord','World scale in metres',-1100,-980).outputs['Object']
        def noise(label,co,scale,depth,x,y):
            n=new('TexNoise',label,x,y)
            n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=depth
            n.inputs['Roughness'].default_value=.59
            link(co,n.inputs['Vector']);return n.outputs['Fac']
        pitch,amplitude,rough,bevel={'Satin':(7100,.000017,.058,.00011),
            'Machined':(9400,.000010,.045,.000067),'Polymer':(5600,.00003,.075,.000143),
            'Overmould':(4300,.000048,.105,.000095),'Enamel':(7300,.000010,.057,.000078)}[label]
        fine=noise('Fine bead',co,pitch,2.45,-530,-970)
        pattern=noise('Gloss breakup',co,520,3,-525,-1360)
        if label in ('Satin','Machined'):
            brush=new('VectorMath','Linear polish',-873,-1910);brush.operation='MULTIPLY'
            link(co,brush.inputs[0]);brush.inputs[1].default_value=(.092,1.,1.23)
            hair=noise('Tool lines',brush.outputs['Vector'],8600,2.05,-537,-1920)
            micro=mathn('ADD',mathn('MULTIPLY',fine,.53,-168,-1190),mathn('MULTIPLY',hair,.47,-168,-1640),68,-1540)
            bs.inputs['Anisotropic'].default_value=.175
        elif label=='Overmould':
            pebbles=new('TexVoronoi','Mould ridges',-530,-1850)
            pebbles.voronoi_dimensions='3D';pebbles.feature='SMOOTH_F1'
            pebbles.inputs['Scale'].default_value=2490.
            pebbles.inputs['Smoothness'].default_value=.38
            link(co,pebbles.inputs['Vector'])
            micro=mathn('SUBTRACT',fine,mathn('MULTIPLY',pebbles.outputs['Distance'],.69,-168,-1650),92,-1315)
        else:micro=fine
        prev=bs.inputs['Normal'].links[0].from_socket
        soften=new('Bevel','Fine machined fillet',726,-280);soften.samples=4
        soften.inputs['Radius'].default_value=bevel;link(prev,soften.inputs['Normal'])
        bump=new('Bump','Micro relief',1160,-570);link(soften.outputs[0],bump.inputs['Normal'])
        bump.inputs['Distance'].default_value=amplitude;bump.inputs['Strength'].default_value=.32 if label!='Overmould' else .54
        link(micro,bump.inputs['Height']);link(bump.outputs[0],bs.inputs['Normal'])
        r=bs.inputs['Roughness'].links[0].from_socket
        delta=mathn('MULTIPLY',mathn('SUBTRACT',mathn('ADD',pattern,fine,148,-952),1.,359,-951),rough,555,-927)
        link(mathn('ADD',r,delta,1075,-22),bs.inputs['Roughness'])
        if label=='Polymer':bs.inputs['Specular IOR Level'].default_value=.38
        if label=='Enamel':
            bs.inputs['Coat Weight'].default_value=.09
            bs.inputs['Coat Roughness'].default_value=.34
        if label=='Overmould':bs.inputs['Specular IOR Level'].default_value=.455
        # Perceived material grain even on face-on portraits, at a fraction of a stop.
        value=mathn('ADD',1,mathn('MULTIPLY',mathn('SUBTRACT',fine,.5,288,-2020),(.45 if label in ('Polymer','Overmould') else .185),539,-2020),821,-1990)
        tint=new('VectorMath','Grain colour',1130,434);tint.operation='SCALE'
        link(bs.inputs['Base Color'].links[0].from_socket,tint.inputs[0]);link(value,tint.inputs['Scale'])
        link(tint.outputs[0],bs.inputs['Base Color'])
