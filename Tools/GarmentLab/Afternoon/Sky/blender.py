"""Editable material nodes for the everyday master. No handlers, embedded Python or runtime add-ons."""
import bpy,json
scene=bpy.context.scene
scene.render.fps=24
scene.frame_start=1
scene.frame_end=720
screen=bpy.data.objects['Weather_sea']
mat=hood_mats[2];mat.name='Afternoon | Weather over water'
design=json.loads((root/'Author/design.json').read_bytes())
palette='   '.join(str(m['id'])+' '+m['label']+' '+m['weather']for m in design['moods'])
tree=mat.node_tree
sky=next(n.image for n in tree.nodes if n.type=='TEX_IMAGE')
noise=bpy.data.images.load(str(root/'Game/WeatherField.png'),check_existing=True)
noise.colorspace_settings.name='Non-Color'
tree.nodes.clear()
link=tree.links.new
def node(kind,title=''):
    n=tree.nodes.new('ShaderNode'+kind)
    n.label=title
    return n
def set_input(a,x):
    if isinstance(x,bpy.types.NodeSocket):link(x,a)
    elif isinstance(x,tuple):a.default_value=(*x,1.) if len(x)==3 and a.type=='RGBA' else x
    else:a.default_value=x
def value(label,default,lo,hi,desc):
    screen[label]=default
    screen.id_properties_ui(label).update(min=lo,max=hi,description=desc)
    n=node('Value',label)
    socket=n.outputs[0];socket.default_value=default
    d=socket.driver_add('default_value').driver
    v=d.variables.new();v.name='param';v.type='SINGLE_PROP';v.targets[0].id=screen;v.targets[0].data_path='["'+label+'"]'
    d.expression='param'
    return socket
def op(code,*args,title=''):
    n=node('Math',title);n.operation=code
    for j,x in enumerate(args):set_input(n.inputs[j],x)
    return n.outputs[0]
def rgb(f,a,b,mode='MIX',title=''):
    n=node('MixRGB',title)
    n.blend_type=mode
    for i,x in enumerate((f,a,b)):set_input(n.inputs[i],x)
    return n.outputs[0]
def pack(x,y):
    n=node('CombineXYZ')
    set_input(n.inputs[0],x);set_input(n.inputs[1],y)
    return n.outputs[0]
def lookup(tex,x,y,title):
    n=node('TexImage',title);n.image=tex;n.extension='REPEAT' if tex==noise else 'EXTEND'
    link(pack(x,y),n.inputs[0])
    return n.outputs[0]
def add(a,b):return op('ADD',a,b)
def mul(a,b):return op('MULTIPLY',a,b)
def sub(a,b):return op('SUBTRACT',a,b)
def sine(v):return op('SINE',v)
def absolute(v):return op('ABSOLUTE',v)
def square(v):return mul(v,v)
def ramp(v,start,stop,label=''):
    n=node('MapRange',label);n.interpolation_type='SMOOTHSTEP'
    n.clamp=True
    for i,x in enumerate([v,start,stop,0.,1.]):set_input(n.inputs[i],x)
    return n.outputs[0]
def split(q):
    n=node('SeparateXYZ');link(q,n.inputs[0])
    return list(n.outputs)
def paint(a,b,f,title=''):return rgb(f,a,b,'ADD',title)
def tint(colour,f):return rgb(1.,colour,f,'MULTIPLY')
mood=value('Emotion',0,0,4,palette)
intensity=value('Intensity',1.,0.,1.,'天气浓度')
speed=value('Speed',1.,0.,3.,'时间倍率')
power=value('Glow',1.12,0.,4.,'投影亮度')
lines=value('Hologram',.66,0.,1.,'扫描线')
flash=value('StormLight',.62,0.,1.,'云中电光')
clk=node('Value','Seconds at 24 fps').outputs[0]
clk.driver_add('default_value').driver.expression='(frame-1)/24.0'
t=mul(speed,clk)
joy,sad,wonder,anger=[mul(intensity,op('MAXIMUM',0.,sub(1.,absolute(sub(mood,float(j)))),title=design['moods'][j]['weather']))for j in range(1,5)]
wet=add(sad,anger)
x,y,_=split(node('TexCoord','Facing UV').outputs['UV'])
z=sub(1.,y)
sea=ramp(z,.720,.727,'Waterline')
r,g,b=split(lookup(noise,sub(x,mul(.014,t)),add(y,mul(.006,t)),'Cloud drift'))
r2,g2,b2=split(lookup(noise,add(mul(1.82,x),mul(.036,t)),sub(mul(1.47,y),mul(.061,t)),'Surface wavelets'))
wave=mul(mul(ramp(z,.723,.761),sub(b2,.5)),add(.009,mul(.018,wet)))
plate=lookup(sky,add(x,mul(.007,sine(add(mul(t,.22),y)))),add(y,wave),'Summer sea')
white=node('RGBToBW');link(plate,white.inputs[0])
luminance=white.outputs[0]
spark=mul(mul(sea,ramp(b2,.69,.95)),sub(1.,ramp(absolute(sub(x,.36)),.04,.19)))
base=paint(plate,(.23,.46,.62),mul(.25,spark))
# Soft disc and its reflected path.
dsun=op('SQRT',add(square(mul(sub(x,.357),.81)),square(sub(z,.294))))
halo=add(mul(1.9,sub(1.,ramp(dsun,.036,.042))),op('EXPONENT',mul(-10.,dsun)))
base=paint(base,(1.,.736,.346),mul(joy,add(halo,mul(spark,.74))),'Sun and reflection')
# Rayleigh light under cloud, two rain planes and expanding ripples.
cloud=add(mul(.71,r),mul(.29,g2))
overcast=rgb(mul(z,z),(.02,.04,.10),(.32,.54,.73))
overcast=paint(overcast,(.18,.22,.27),cloud)
storm=rgb(cloud,(.026,.016,.072),(.28,.128,.277))
water=paint((.006,.026,.072),(.24,.38,.52),luminance)
dark=rgb(sea,rgb(anger,overcast,storm),water)
base=rgb(wet,base,dark,title='Overcast')
def rain(freq,rate,aspect):
    X=mul(freq,sub(x,mul(z,add(.108,mul(.16,anger)))))
    Z=mul(aspect,sub(z,mul(t,rate)))
    random=lookup(noise,mul(op('FLOOR',X),.072),mul(op('FLOOR',Z),.113),'Rain offsets')
    u,v,w=split(random)
    dx=absolute(sub(op('FRACT',X),add(.25,mul(.5,u))))
    dy=absolute(sub(op('FRACT',Z),add(.21,mul(.56,v))))
    return mul(mul(sub(1.,ramp(dx,.0,.059)),sub(1.,ramp(dy,.0,.203))),ramp(w,.38,.63))
drops=add(rain(37.,.53,7.),mul(.57,rain(63.,.76,13.)))
px=mul(x,13.);py=mul(y,41.)
age=op('FRACT',add(t,add(mul(.46,op('FLOOR',px)),mul(.79,op('FLOOR',py)))))
rad=op('SQRT',add(square(sub(op('FRACT',px),.5)),square(sub(op('FRACT',py),.5))))
circles=mul(mul(sub(1.,age),sea),sub(1.,ramp(absolute(sub(rad,mul(.44,age))),.012,.062)))
base=paint(base,(.39,.68,.92),mul(wet,add(mul(.78,drops),mul(.22,circles))),'Rain')
# Isolated fork and glow, no full-screen strobe.
phase=op('FRACT',mul(t,.146))
pulse=mul(ramp(phase,.12,.142),sub(1.,ramp(phase,.146,.208)))
dx=absolute(sub(x,add(.44,add(mul(.098,sub(g,.5)),add(mul(.035,sub(b2,.5)),mul(-.207,sub(z,.34)))))))
strike=mul(mul(ramp(z,.18,.231),sub(1.,ramp(z,.53,.60))),sub(1.,ramp(dx,.0007,.0038)))
base=paint(base,(1.,.69,.98),mul(mul(anger,flash),mul(pulse,add(strike,mul(.20,op('EXPONENT',mul(dx,-14.)))))),'Lightning')
# Curtains, stars and their reflection.
band=add(.365,add(mul(.076,sine(add(mul(7.,x),mul(t,.34)))),mul(.044,sine(sub(mul(13.,x),mul(t,.20))))))
hy=sub(z,mul(sea,mul(2.75,sub(z,.72))))
delta=sub(band,hy)
beam=mul(op('EXPONENT',mul(-10.,absolute(delta))),ramp(delta,-.113,-.022))
strands=lookup(noise,add(mul(x,4.08),mul(t,.034)),add(mul(y,.047),mul(.016,t)),'Curtains')
shine=mul(beam,add(.24,mul(1.5,square(split(strands)[1]))))
midnight=paint((.003,.011,.061),(.067,.104,.22),square(z))
midnight=rgb(sea,midnight,paint((.004,.018,.036),(.09,.17,.28),luminance))
rays=rgb(g,(.023,.84,.68),(.32,.17,.94))
skyGlow=paint(midnight,rays,mul(shine,sub(1.,mul(.47,sea))))
stars=node('TexVoronoi','Stars');stars.voronoi_dimensions='2D';stars.inputs['Scale'].default_value=35.
link(pack(mul(.81,x),z),stars.inputs['Vector'])
star=mul(sub(1.,ramp(stars.outputs['Distance'],.014,.048)),mul(ramp(r2,.55,.77),sub(1.,sea)))
base=rgb(wonder,base,paint(skyGlow,(.62,.84,1.),star),title='Aurora')
scan=mul(.041,sine(sub(mul(z,854.513),mul(t,1.18))))
radius=mul(2.,op('SQRT',add(square(sub(x,.5)),square(sub(y,.5)))))
base=tint(base,mul(add(1.,mul(scan,lines)),sub(1.,mul(.42,ramp(radius,.76,1.)))))
base=paint(base,(.056,.21,.38),mul(lines,ramp(radius,.94,.99)),'Glass edge')
finish=node('Emission','Curved display');link(base,finish.inputs['Color']);link(power,finish.inputs['Strength'])
out=node('OutputMaterial');link(finish.outputs[0],out.inputs['Surface'])
# Place the graph in dependency columns. Keep the user controls easy to locate.
heights={};depths={}
def arrange(n):
    if n in depths:return depths[n]
    col=1+max((arrange(l.from_node) for i in n.inputs for l in i.links),default=-1)
    depths[n]=col;offset=heights.get(col,0.)
    n.location=(col*280, -offset);heights[col]=offset+(440 if n.type in ('TEX_IMAGE','TEX_VORONOI') else 300)
    return col
arrange(out)
for n,d in depths.items():n.location.x-=depths[out]*280
# Use Fresnel transmission instead of a constant overprint in the editable master.
glass=hood_mats[4];nt=glass.node_tree
fresnel=nt.nodes.new('ShaderNodeFresnel');fresnel.inputs['IOR'].default_value=1.495;fresnel.location=(-320,290)
nt.links.new(fresnel.outputs[0],nt.nodes.get('Principled BSDF').inputs['Alpha'])
bpy.ops.object.select_all(action='DESELECT')
screen.select_set(True);bpy.context.view_layer.objects.active=screen
for layout in bpy.data.screens:
    for area in layout.areas:
        if area.type=='PROPERTIES':area.spaces.active.context='OBJECT'
        if area.type=='VIEW_3D':
            view=area.spaces.active.region_3d
            view.view_location=(0,-.056,1.44)
            view.view_distance=1.06
note=bpy.data.texts.new('午后 · 玻璃里的天气')
note.write('选中 Weather_sea，物体属性 → 自定义属性 → Emotion。播放时间线让天气流动。\n'+palette+'\nIntensity 控制从平静到当前情绪的浓度。StormLight 置零可关闭闪电。\nUE 材质为主版本，节点材质在 Blender 中近似表现。')
