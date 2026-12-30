"""R5 finish. R4's close-up texture nodes apply only to untouched, unpolished regions."""
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[1]))
from R4.studio_finish import layer as previous_layer
def layer(sc):
    armor=next(o.data.materials[0] for o in sc.objects if o.type=='MESH' and o.get('finish')=='slate')
    previous_layer(sc)
    variants={}
    for o in sc.objects:
        z=o.get('finish_zone','Original')
        if o.type!='MESH' or z=='Original':continue
        f=o['finish']
        if f=='glass':continue
        if z=='TopBand':
            # On the one-piece receiver the UV mask fades into unmodified grip texture.
            mat=o.data.materials[0].copy();mat.name='P18_FrameTransition';o.data.materials[0]=mat
            nt=mat.node_tree;new=nt.nodes.new;link=nt.links.new
            bs=nt.nodes.get('Principled BSDF')
            tc=new('ShaderNodeTexCoord');tc.location=(-1100,800)
            sep=new('ShaderNodeSeparateXYZ');sep.location=(-820,800);link(tc.outputs['Object'],sep.inputs[0])
            ramp=new('ShaderNodeMapRange');ramp.clamp=True;ramp.location=(-580,800)
            ramp.inputs['From Min'].default_value=.000218*59
            ramp.inputs['From Max'].default_value=.000218*68
            link(sep.outputs[2],ramp.inputs['Value'])
            for typ in ['BUMP','BEVEL']:
                for n in [a for a in nt.nodes if a.type==typ]:
                    sk=n.inputs['Strength' if typ=='BUMP' else 'Radius']
                    strength=new('ShaderNodeMapRange');strength.location=(150,1060 if typ=='BUMP' else 760)
                    strength.inputs['To Min'].default_value=sk.default_value
                    strength.inputs['To Max'].default_value=0
                    link(ramp.outputs[0],strength.inputs['Value']);link(strength.outputs[0],sk)
            for key,channel in [('Base Color','BC'),('Roughness',None)]:
                blend=new('ShaderNodeMixRGB');blend.location=(1180,1120 if channel else 800)
                link(ramp.outputs[0],blend.inputs[0])
                link(bs.inputs[key].links[0].from_socket,blend.inputs[1])
                source=nt.nodes.get('BC').outputs[0] if channel else next(n for n in nt.nodes if n.type=='SEPARATE_COLOR').outputs[1]
                link(source,blend.inputs[2]);link(blend.outputs[0],bs.inputs[key])
            continue
        if z=='Control':k='Switch'
        elif f in ('pit','gasket','shadow','void','cut'):k='Recess'
        elif f in ('vapor','light','led','prism','blackglass','lensdot','ruby'):k='Glass'
        elif f in ('slate','beadblast','signal','tempered','cast','WornPVD','amber'):k='Gloss'
        else:k='Polished'
        if k not in variants:
            mat=variants[k]=armor.copy();mat.name='P18_R5_'+k
            nt=mat.node_tree;bs=nt.nodes.get('Principled BSDF')
            # Mirror-smooth response on the marked exterior, even at the atlas seam.
            for l in list(bs.inputs['Normal'].links):nt.links.remove(l)
            coat,rough,ior={'Switch':(.075,.18,.37),'Recess':(.025,.24,.29),
                'Glass':(.30,.082,.41),'Gloss':(.34,.134,.53),'Polished':(.17,.15,.46)}[k]
            bs.inputs['Coat Weight'].default_value=coat;bs.inputs['Coat Roughness'].default_value=rough
            bs.inputs['Specular IOR Level'].default_value=ior
        o.data.materials[0]=variants[k]
