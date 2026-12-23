"""The studio and UE share the same time-stamped blade ribbons and palette."""
import bpy,json,math
from mathutils import Vector

def build_mesh(data):
    points=[];faces=[];uv=[];emission=[]
    for strip in data['strips']:
        layer=strip['kind']
        _,color,life=data['layers'][layer]
        for j,(t,pair) in enumerate(zip(strip['t'],strip['edges'])):
            def smooth(val):
                x=min(1.,max(0.,val))
                return x*x*(3.-2.*x)
            fade=smooth((t-24.)/7.)*smooth((105.-t)/11.)
            i=len(points)
            for side,(x,y,z) in enumerate(pair):
                points.append((x*.01,-y*.01,z*.01))
                uv.append((t/150.,float(side)))
                emission.append((*[v*fade*1.65 for v in color],life/20.))
            if j:faces.extend(((i-2,i-1,i),(i,i-1,i+1)))
    me=bpy.data.meshes.new('Whirlwind • timed gold edge')
    me.from_pydata(points,[],faces)
    me.update()
    layer=me.uv_layers.new(name='StrokeTime')
    layer.data.foreach_set('uv',[axis for face in faces for vertex in face for axis in uv[vertex]])
    attr=me.color_attributes.new(name='Glow',type='FLOAT_COLOR',domain='POINT')
    attr.data.foreach_set('color',[v for color in emission for v in color])
    return me

def setup_material(start,title):
    mat=bpy.data.materials.new(title)
    mat.use_nodes=True
    if hasattr(mat,'surface_render_method'):mat.surface_render_method='BLENDED'
    tree=mat.node_tree
    tree.nodes.clear()
    def node(kind,x,y):
        item=tree.nodes.new('ShaderNode'+kind)
        item.location=(x,y)
        return item
    link=tree.links.new
    frame=node('Value',-1280,480)
    frame.label='Animation frame'
    for tick in (-1,142):
        frame.outputs[0].default_value=float(tick)
        frame.outputs[0].keyframe_insert('default_value',frame=start+tick)
    act=tree.animation_data.action
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for k in fc.keyframe_points:k.interpolation='LINEAR'
    uv=node('TexCoord',-1620,50)
    split=node('SeparateXYZ',-1440,50);link(uv.outputs['UV'],split.inputs[0])
    color=node('VertexColor',-1420,-310);color.layer_name='Glow'
    def op(operation,x,y,*args,clamp=False):
        n=node('Math',x,y);n.operation=operation;n.use_clamp=clamp
        for i,source in enumerate(args):
            if isinstance(source,(int,float)):n.inputs[i].default_value=source
            else:link(source,n.inputs[i])
        return n.outputs[0]
    time=op('MULTIPLY',-1200,190,split.outputs[0],150.)
    lifetime=op('MULTIPLY',-1200,-240,color.outputs[1],20.)
    age=op('SUBTRACT',-1010,420,frame.outputs[0],time)
    alive=op('GREATER_THAN',-820,530,age,-.08)
    ratio=op('DIVIDE',-820,260,age,lifetime,clamp=True)
    tail=op('SUBTRACT',-630,260,1.,ratio)
    tail=op('MULTIPLY',-440,260,tail,tail)
    v=split.outputs[1]
    profile=op('SUBTRACT',-995,-60,1.,v)
    profile=op('MULTIPLY',-805,-60,profile,v)
    glow=op('MULTIPLY',-615,-60,profile,4.)
    power=op('MULTIPLY',-210,320,alive,tail)
    power=op('MULTIPLY',-30,320,power,glow)
    emit=node('Emission',185,250);link(power,emit.inputs['Strength']);link(color.outputs[0],emit.inputs['Color'])
    tr=node('BsdfTransparent',200,40)
    add=node('AddShader',434,240)
    link(tr.outputs[0],add.inputs[0]);link(emit.outputs[0],add.inputs[1])
    link(add.outputs[0],node('OutputMaterial',630,240).inputs[0])
    return mat

def install(folder,work,reel_offset):
    src=next(s for s in bpy.data.scenes if s.name.endswith('· Whirlwind'))
    advancing=folder.name in ('Stage4AttacksR7','Stage4AttacksR8','Stage4AttacksR9')
    src.camera.data.ortho_scale=6.22 if advancing else 5.12
    def copy_view(title,tilt,width):
        # A copied, unreferenced scene can have zero users on a background
        # save. Register it explicitly and share the hero's real action.
        sc=bpy.data.scenes.new(title)
        sc.use_fake_user=True
        for col in src.collection.children:sc.collection.children.link(col)
        for ob in src.collection.objects:
            if ob.type!='CAMERA':sc.collection.objects.link(ob)
        sc.world=src.world
        sc.frame_start=src.frame_start;sc.frame_end=src.frame_end
        sc.render.engine=src.render.engine
        sc.render.fps=src.render.fps;sc.render.fps_base=src.render.fps_base
        sc.render.resolution_x=src.render.resolution_x;sc.render.resolution_y=src.render.resolution_y
        sc.render.resolution_percentage=src.render.resolution_percentage
        sc.cycles.samples=src.cycles.samples;sc.cycles.device=src.cycles.device
        sc.sync_mode=src.sync_mode
        for key in src.keys():sc[key]=src[key]
        for item in src.timeline_markers:sc.timeline_markers.new(item.name,frame=item.frame)
        ca=src.camera.copy();ca.data=src.camera.data.copy()
        sc.collection.objects.link(ca);sc.camera=ca
        ori=Vector((-.32,-1.,tilt)).normalized()
        ca.location=Vector((0,0,1.05))+ori*8.
        ca.rotation_euler=(-ori).to_track_quat('-Z','Y').to_euler()
        ca.data.ortho_scale=width
        sc.render.filepath=str(work/'UserRenders'/title/'####')
        return sc
    bare=copy_view('11 旋风 · 动作分解',.24,3.80)
    high=copy_view('10 旋风 · 俯视',2.55,5.03)
    if advancing:
        from attack_studio import move,travel
        values=travel(folder,'Whirlwind')
        span=values[-1]/100.
        side=copy_view('12 旋风 · 推进全程',.12,9.85)
        for sc,orient,centre,width in [
            (src,(-.76,-1.,.51),0.,6.22),(bare,(-1.,-.45,.21),0.,4.14),
            (high,(-.05,-.18,1.),span*.5,9.7),(side,(-1.,0.,.18),span*.5,9.85)]:
            cam=sc.camera
            ray=Vector(orient).normalized()
            cam.location=Vector((0.,-centre,1.0))+ray*10.
            cam.rotation_euler=(-ray).to_track_quat('-Z','Y').to_euler()
            cam.data.ortho_scale=width
            if sc in (src,bare):move(cam,values,.01)
        side.render.resolution_x=2400;side.render.resolution_y=960
        high.render.resolution_x=1400;high.render.resolution_y=2000
        mat=bpy.data.materials.new('Advance • distance')
        mat.diffuse_color=(.4,.235,.082,1.)
        mat.use_nodes=True
        mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=mat.diffuse_color
        points=[];faces=[]
        for i in range(9):
            y=span if i==8 else .5*i
            x=.58 if i in (0,8) else (-.63 if i%2 else -.46)
            j=len(points);faces.append([j,j+1,j+2,j+3])
            points.extend([(-.80,-y-.009,-.006),(x,-y-.009,-.006),(x,-y+.009,-.006),(-.80,-y+.009,-.006)])
        line=bpy.data.meshes.new('Whirlwind travel')
        line.from_pydata(points,[],faces);line.materials.append(mat);line.update()
        guide=bpy.data.objects.new('Whirlwind • half metre',line)
        side.collection.objects.link(guide)
        high.collection.objects.link(guide)
    high.frame_set(0);bare.frame_set(0)
    data=json.loads((folder/'FX/Wake.json').read_bytes())
    me=build_mesh(data)
    def add(sc,mesh,start):
        mat=setup_material(start,'PG • Gold crest '+str(start))
        mesh.materials.clear();mesh.materials.append(mat)
        ob=bpy.data.objects.new('FX • Whirlwind '+str(start),mesh)
        ob.visible_shadow=False
        sc.collection.objects.link(ob)
        return ob
    wake=add(src,me,0)
    high.collection.objects.link(wake)
    if advancing:side.collection.objects.link(wake)
    if reel_offset is not None:
        reel=next(sc for sc in bpy.data.scenes if sc.name.startswith('00 '))
        reel.camera.data.ortho_scale=6.54 if advancing else 4.95
        add(reel,me.copy(),reel_offset)
    src.frame_set(0)
