# Revised presentation finishes. All controls operate on this local study copy.
# Place the live Fire Lance-specific wood stock, which includes its original woven scarf.
import json
path=S.parent/'R18_SeamContinuity/FactoryStock'
front=next(o for o in old if o.name.startswith('Existing project'))
bm=bmesh.new();bm.from_mesh(front.data)
bmesh.ops.delete(bm,geom=[f for f in bm.faces if (front.matrix_world@f.calc_center_median()).y>.163 or ((front.matrix_world@f.calc_center_median()).y>.13 and (front.matrix_world@f.calc_center_median()).z>-.056)],context='FACES')
bm.to_mesh(front.data);bm.free();front.data.update()
offset=Vector(json.loads((path/'factory_ready.json').read_text())['stock_frame_translation'])
xf=Matrix.Translation(Vector((.0008,-.066,.014))) @ Matrix.Scale(.985,4)
with bpy.data.libraries.load(str(path/'AKM_RedRidge_R18_FactoryWood_Master.blend'),link=False) as (_,data):
    data.objects=list(_.objects)
for o in data.objects:
    if o and o.type=='MESH':
        stage.objects.link(o);o.matrix_world=xf.inverted()@Matrix.Translation(offset)@o.matrix_world
        if 'scarf' in o.name:apply(o,cf)
        elif len(o.data.polygons)>600:o.data.materials[0]=front.data.materials[0]
        elif o.data.materials[0].name.startswith('RR'):apply(o,cf)
        else:o.data.materials[0]=front.data.materials[0]
        print('STOCK',o.name,len(o.data.polygons),o.dimensions[:])
def finish(m,c,ms,rough):
    p=m.node_tree.nodes['Principled BSDF'];n=m.node_tree.nodes;l=m.node_tree.links.new
    p.inputs['Coat Weight'].default_value=.255;p.inputs['Coat Roughness'].default_value=.175
    p.inputs['Metallic'].default_value=ms
    def v(key,x,y):
        q=n.new(key);q.location=(x,y);return q
    tex=v('ShaderNodeTexCoord',-1250,780);tex.object=anchor
    stretch=v('ShaderNodeVectorMath',-1070,780);stretch.operation='MULTIPLY';stretch.inputs[1].default_value=(1.,.032,1.)
    l(tex.outputs['Object'],stretch.inputs[0])
    band=v('ShaderNodeTexNoise',-864,780);band.inputs['Scale'].default_value=5450.;band.inputs['Detail'].default_value=2.
    l(stretch.outputs[0],band.inputs[0])
    fleck=v('ShaderNodeTexNoise',-860,1020);fleck.inputs['Scale'].default_value=3420.;fleck.inputs['Detail'].default_value=3.3
    l(tex.outputs['Object'],fleck.inputs[0])
    combined=v('ShaderNodeMixRGB',-643,780);combined.inputs[0].default_value=.33
    l(band.outputs[0],combined.inputs[1]);l(fleck.outputs[0],combined.inputs[2])
    r=v('ShaderNodeValToRGB',-434,815)
    for el,pct,mult in zip(r.color_ramp.elements,(.29,.715),(.78,1.20)):el.position=pct;el.color=(*[x*mult for x in c],1.)
    l(combined.outputs[0],r.inputs[0]);l(r.outputs[0],p.inputs['Base Color'])
    r2=v('ShaderNodeMapRange',-410,510);r2.inputs[1].default_value=.31;r2.inputs[2].default_value=.69
    r2.inputs[3].default_value=rough-.05;r2.inputs[4].default_value=rough+.055
    l(fleck.outputs[0],r2.inputs[0]);l(r2.outputs[0],p.inputs['Roughness'])
    for t in n:
        if t.type=='BUMP':t.inputs['Distance'].default_value= .000018;t.inputs['Strength'].default_value=.15
for m,c,mt,r in [(silk,(.305,.0044,.0085),.79,.248),(ruby,(.137,.0018,.005),.76,.26),(burg,(.046,.0008,.0019),.68,.305),(brass,(.6,.249,.081),.92,.275),(dark,(.017,.022,.029),.7,.346),(steel,(.091,.108,.13),.84,.291),(cu,(.24,.064,.015),.96,.265)]:
    finish(m,c,mt,r)
for i,m in enumerate(jewel):
    p=m.node_tree.nodes['Principled BSDF']
    c=p.inputs['Base Color'].default_value
    p.inputs['Base Color'].default_value=(c[0]*.44,c[1]*.36,c[2]*.61,1)
    p.inputs['Metallic'].default_value=.41;p.inputs['Roughness'].default_value=.106
    p.inputs['Coat Weight'].default_value=.56;p.inputs['Coat Roughness'].default_value=.088
    p.inputs['Transmission Weight'].default_value=.43;p.inputs['IOR'].default_value=1.67;p.inputs['Emission Strength'].default_value=.015
for node in cf.node_tree.nodes:
    if node.type=='VALTORGB':
        node.color_ramp.elements[0].color=(.004,.005,.008,1)
        node.color_ramp.elements[1].color=(.031,.036,.045,1)
    if node.type=='MATH' and node.inputs[1].default_value==395:node.inputs[1].default_value=758.
    if node.type=='BUMP':
        node.inputs['Distance'].default_value=.000046;node.inputs['Strength'].default_value=.16
    if node.type=='BSDF_PRINCIPLED':
        node.inputs['Coat Weight'].default_value=.10;node.inputs['Roughness'].default_value=.286;node.inputs['Metallic'].default_value=.64
# Fine folded red panels with a dark hollow along their central rib, forked copper binding and shallow milled chamfers.
def shard(label,boundary,pole,facet_mats):
    L=len(boundary)
    v=[(side*32.65,y,z) for y,z,x in boundary]+[(side*x,y,z) for y,z,x in boundary]+[(side*pole[2],pole[0],pole[1])]
    faces=[list(range(L))];idx=[0]
    for i in range(L):
        j=(i+1)%L
        faces.extend([(i,j,L+j,L+i),(i+L,j+L,2*L)])
        idx.extend([0,1+(i%len(facet_mats))])
    form('B / '+label,v,faces,[burg]+facet_mats,.29,False,idx)
def signed(n,y,z,x,size,text,mat,depth=.042):
    q=bpy.data.curves.new(n,'FONT');q.body=text;q.align_x='CENTER';q.align_y='CENTER';q.size=size*.001;q.extrude=.001*depth;q.bevel_depth=.000012
    q.font=bpy.data.fonts.load('C:/Windows/Fonts/bahnschrift.ttf',check_existing=True)
    q.space_character=1.27
    ob=bpy.data.objects.new(n,q);active.objects.link(ob);q.materials.append(mat)
    ob.matrix_world=Matrix(((0,0,side,x*.001*side),(side,0,0,y*.001),(0,1,0,z*.001),(0,0,0,1)))
def crest(seat,slot=0):
    ring('Ruby face / glass bevel',-19.9,32.28,[(35.0,25.94),(35.7,25.37),(35.7,25.07),(35.12,24.73)],cu,6,0,.033)
    ring('Engine turned inner reveal',-19.9,32.28,[(38.65,13.4),(39.04,13.0),(39.04,12.8),(38.58,12.5)],brass,6,0,.028)
    signed('House mark',-687,21.35,31.93,4.95,'FL  /  24',edge)
for side in (1,-1):
    active=base;crest(1)
    # Bronze inlays wrap upwards into the dark rear collar.
    plate('Lower ferrule',[(-70,14),(-47,23),(-39,6.25),(-46,7.4)],27.,32.56,burg,.31)
    plate('Inner edge',[(-68,13.9),(-46,23),(-45.4,21.3)],31.9,32.82,brass,.11)
    active=lance
    plate('B / satin backing',[(-642,34),(-428,65),(-448,52),(-253,56),(-273,44),(-55,46),(-43,32),(-53,16),(-146,8),(-455,6)],24.55,33.42,dark,.69)
    plate('B / upper copper blade',[(-635,34),(-433,63.45),(-461,49.45),(-257.,54.6),(-278,42.4),(-55.4,44.37),(-56,42.8),(-283,40.89),(-263,52.7),(-469,47.71),(-442.82,60.8)],33.,33.87,brass,.141)
    plate('B / lower copper blade',[(-629,33.7),(-454,7.18),(-239,9.8),(-268,11.04),(-451,9.2)],32.29,33.98,cu,.097)
    shard('Lead flame',[(-620,35,34.1),(-448,59.3,33.97),(-485,37.05,35.7)],(-495,42.33,37.2),[silk,ruby,ruby])
    shard('Dark lower leaf',[(-619,33.24,34.1),(-486.,31.92,35.38),(-455.,10.16,33.7)],(-500.,26.7,36.82),[ruby,silk,burg])
    shard('Upper vane',[(-477.46,37.,35.3),(-460.,46.6,34.2),(-269.9,51.22,34.1),(-309,34.,35.65)],(-351,40.92,37.1),[burg,silk,ruby,ruby])
    shard('Lower vane',[(-478.18,31.28,35.5),(-310.,27.83,35.),(-269.,13.48,33.97),(-447.,10.24,34.)],(-379.,19.78,36.36),[ruby,silk,burg,ruby])
    shard('Upper shaft',[(-300.1,33.88,35.3),(-282.,39.38,34.3),(-60.,41.29,33.89),(-54.6,32.03,35.62)],(-150.,36.98,36.51),[ruby,silk,burg,ruby])
    shard('Lower shaft',[(-300.,27.64,35.7),(-55.,27.24,35.6),(-61.,17.68,34.),(-144.,10.11,34.),(-261.,12.53,33.9)],(-202.,20.35,36.84),[ruby,burg,silk,burg,ruby])
    plate('B / copper thread',[(-624.,34.),(-485.,35.5),(-308.,31.89),(-53.,30.),(-53.,29.13),(-308.,29.81),(-485.,33.35)],33.4,34.48,brass,.115)
    plate('B / pointed ferrule',[(-592,34.2),(-486.,36.1),(-457.,34.2),(-486,32.58)],33.96,34.8,brass,.13)
    plate('B / lancet slit',[(-550,34.18),(-486.,35.32),(-479.,34.35),(-486.,33.55)],34.54,34.98,burg,.055)
    plate('B / inlet',[(-267,43.),(-245.,55.),(-91.,55.),(-79.,65.),(-243.,65.)],28.4,33.41,dark,.62)
    plate('B / inset',[(-245,56.2),(-95,56.2),(-86.1,63.77),(-239.5,63.77)],33.19,33.59,black,.16)
    for j in range(8):
        y=-235+j*6.65
        plate('B / bronze flute',[(y-2.85,56.72),(y-1.62,56.72),(y+3.46,63.18),(y+2.21,63.18)],33.27,33.94,brass if j<2 else steel,.092)
    signed('B / engraved edition',-136.8,59.76,33.68,6.28,'FIRE LANCE     /     R24',edge)
    for i in [1]:
        plate('B / pin channel',circle(-307,30.76,2.56,6),33.7,35.88,dark,.15) if i>0 else None
    screw(-307.,30.76,35.84,1.52)
    plate('B / bezel lead in',[(-66.,17.),(-49.,26.),(-51.,23.),(-61.,16.)],33.2,34.,cu,.15)
