import sys,bpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths_r import *
def files(label):
    if label.startswith('TailSurface_1'):
        td=ROOT/'SourceAssets/MeshyPerformanceStock20260913/Textures'
        return {k:td/(k+'.png') for k in ('BaseColor','Normal','Metallic','Roughness')}
    if label=='M_BL01_Graphite_4K':
        td=A.parent/'BlessedLaser_20261219/Model_R2/Textures'
        return {k:td/('T_BL01_'+k+'_4K.png') for k in ('BaseColor','NormalGL','ORM','Emissive')}
    prefix={'TailSurface_00':A/'Game_R1/Source/T_725_Walnut_','TailSurface_01':A/'Game_R1/Source/T_725_Bluing_','TailSurface_02':stock/'Textures/T_725_Furniture_','AP7_InlaidSteel':fit/'T_725_Seat_'}[label]
    return {k:Path(str(prefix)+k+'.png') for k in ('BaseColor','NormalDX','ORM')}
def surface(label,key,t):
    low=t=='lo'
    m=bpy.data.materials.new(label if low else 'Reference • '+label)
    m.use_nodes=True;n=m.node_tree.nodes;connect=m.node_tree.links.new
    bs=n.get('Principled BSDF');bs.location=(620,320)
    n.get('Material Output').location=(960,320)
    def node(typ,x,y):
        a=n.new('ShaderNode'+typ);a.location=(x,y);return a
    def img(p,y,data=True,uv=None):
        a=node('TexImage',-1380,y);a.width=240
        a.image=bpy.data.images.load(str(p),check_existing=True)
        a.image.colorspace_settings.name='Non-Color' if data else 'sRGB'
        if uv:connect(uv,a.inputs[0])
        return a.outputs[0]
    def rgb(c,x,y):
        s=node('SeparateColor',x,y);connect(c,s.inputs[0]);return s.outputs
    def norm(src,dx,x,y,name,strength):
        if dx:
            r=rgb(src,x,y)
            inv=node('Math',x+167,y-95);inv.operation='SUBTRACT';inv.inputs[0].default_value=1
            connect(r[1],inv.inputs[1])
            join=node('CombineColor',x+330,y)
            for i,k in enumerate((r[0],inv.outputs[0],r[2])):connect(k,join.inputs[i])
            src=join.outputs[0]
        b=node('NormalMap',x+520,y);b.uv_map=name;b.inputs['Strength'].default_value=strength;connect(src,b.inputs[1]);return b.outputs[0]
    fs=files(label)
    base=img(fs['BaseColor'],760,False)
    if 'ORM' in fs:
        sep=rgb(img(fs['ORM'],430),-1050,420)
        connect(sep[1],bs.inputs['Roughness']);connect(sep[2],bs.inputs['Metallic'])
    else:
        connect(img(fs['Metallic'],420),bs.inputs['Metallic']);connect(img(fs['Roughness'],110),bs.inputs['Roughness'])
    if 'Emissive' in fs:
        connect(img(fs['Emissive'],1080,False),bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value=.47
    if label=='TailSurface_00':
        bs.inputs['Coat Weight'].default_value=.23;bs.inputs['Coat Roughness'].default_value=.19
    path=next(k for k in fs if k.startswith('Normal'))
    out=norm(img(fs[path],-190),path=='NormalDX',-1040,-190,'UVMap',.72)
    if low:
        uv=node('UVMap',-1590,-735);uv.uv_map='Projection'
        prefix=str(OUT/'Maps'/('T_725_'+key+'_'))
        def baked(k,y):return img(Path(prefix+k+'.png'),y,True,uv.outputs[0])
        # Blend motor-surface and projected macro normals in the same world frame.
        delta=norm(baked('DetailDX',-560),True,-1040,-540,'Projection',.87)
        geo=node('NewGeometry',-470,-805)
        sub=node('VectorMath',-210,-560);sub.operation='SUBTRACT'
        connect(delta,sub.inputs[0]);connect(geo.outputs['Normal'],sub.inputs[1])
        add=node('VectorMath',-18,-200);add.operation='ADD'
        connect(out,add.inputs[0]);connect(sub.outputs[0],add.inputs[1])
        nn=node('VectorMath',218,-200);nn.operation='NORMALIZE'
        connect(add.outputs[0],nn.inputs[0]);out=nn.outputs[0]
        occ=baked('AO',-903)
        mix=node('MixRGB',250,520);mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.16
        connect(base,mix.inputs[1]);connect(occ,mix.inputs[2]);base=mix.outputs[0]
        # These art controls stay available for paint work, with no parallax pass in the game budget.
        baked('Height16',-1242);baked('Curvature',-1570)
    connect(base,bs.inputs['Base Color']);connect(out,bs.inputs['Normal'])
    return m
