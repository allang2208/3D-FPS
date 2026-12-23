"""Review-only stone floor, contact marks and ballistic embers on the baked action.
Screen capture and runtime state are not needed. Geometry is evaluated in moving character space.
"""
from pathlib import Path
import bpy,math,json,random
from mathutils import Vector
from math import sin,cos,pi,exp
def install(root,floor):
    scene=bpy.context.scene
    floor.location.z=.02
    nt=floor.data.materials[0].node_tree
    bs=nt.nodes.get('Principled BSDF')
    node=nt.nodes.new
    def connect(a,b):nt.links.new(a,b)
    geo=next(x for x in nt.nodes if x.type=='NEW_GEOMETRY')
    ramp=next(x for x in nt.nodes if x.type=='VALTORGB')
    shift=node('ShaderNodeVectorMath');shift.operation='ADD'
    connect(geo.outputs['Position'],shift.inputs[0])
    # Wide rectangular flagstones give a reliable reference for the planted hand and feet.
    tex=node('ShaderNodeTexBrick')
    tex.offset=.5;tex.offset_frequency=2
    for k,v in [('Scale',1.),('Brick Width',94.),('Row Height',63.),('Mortar Size',.53),
                ('Mortar Smooth',.64),('Color1',(.72,.74,.77,1)),('Color2',(1.02,1.02,1.,1)),('Mortar',(.28,.27,.28,1))]:
        tex.inputs[k].default_value=v
    connect(shift.outputs[0],tex.inputs['Vector'])
    noise=node('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=.095;noise.inputs['Detail'].default_value=4.
    connect(shift.outputs[0],noise.inputs['Vector'])
    mul=node('ShaderNodeMixRGB');mul.blend_type='MULTIPLY';mul.inputs[0].default_value=.9
    connect(ramp.outputs[0],mul.inputs[1]);connect(tex.outputs['Color'],mul.inputs[2])
    grain=node('ShaderNodeMixRGB');grain.blend_type='MULTIPLY';grain.inputs[0].default_value=.37
    connect(mul.outputs[0],grain.inputs[1]);connect(noise.outputs[0],grain.inputs[2])
    connect(grain.outputs[0],bs.inputs['Base Color'])
    bump=node('ShaderNodeBump');bump.inputs['Strength'].default_value=.28;bump.inputs['Distance'].default_value=.58
    connect(noise.outputs[0],bump.inputs['Height']);connect(bump.outputs[0],bs.inputs['Normal'])
    loop=json.loads((root/'Master/Move_edge.json').read_text())[:-1]
    def contact(f,age):
        # Reduce the integer index, not the float. A negative sub-frame
        # epsilon can otherwise round to exactly one past the last sample.
        index=f-age*60.
        a=math.floor(index)
        pt=Vector(loop[a%len(loop)]).lerp(Vector(loop[(a+1)%len(loop)]),index-a)
        pt.y+=70*age;pt.z=.1
        return pt
    def material(name,c,glow=0.):
        m=bpy.data.materials.new(name);m.use_nodes=True
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value=(*c,1);p.inputs['Roughness'].default_value=.91
        p.inputs['Specular IOR Level'].default_value=0.
        if glow:
            p.inputs['Emission Color'].default_value=(*c,1);p.inputs['Emission Strength'].default_value=glow
        return m
    hot=[material('White hot',(1.,.55,.09),26),material('Red hot',(1.,.13,.006),12),material('Fading',(1.,.054,.003),3)]
    mark=[material('Shadow',(.009,.008,.006)),material('Fresh stone',(.22,.156,.08)),material('Traces',(.07,.056,.036)),
          material('Score hot',(.65,.085,.002),3.),material('Afterglow',(.25,.023,.002),.8)]
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=1)
    seed=bpy.context.object
    seed.data.materials.append(hot[0])
    seed.material_slots[0].link='OBJECT'
    sparks=[]
    for i in range(42):
        ob=seed if i==0 else seed.copy()
        if i:scene.collection.objects.link(ob)
        ob.visible_shadow=False;ob.visible_diffuse=False;ob.rotation_mode='QUATERNION'
        sparks.append(ob)
    mesh=bpy.data.meshes.new('Bevel score')
    trail=bpy.data.objects.new('Dragged groove',mesh);scene.collection.objects.link(trail)
    trail.visible_shadow=False
    for m in mark: mesh.materials.append(m)
    emitter=bpy.data.lights.new('Glints','POINT');emitter.color=(1.,.218,.022);emitter.shadow_soft_size=12
    lamp=bpy.data.objects.new('Glints',emitter);scene.collection.objects.link(lamp)
    def update(sc,*_):
        f=sc.frame_current
        shift.inputs[1].default_value=(9.,25.-70*f/60.,0.)
        src=contact(f,0)
        lamp.location=src+Vector((0,0,6))
        emitter.energy=2700+1750*sin(f*1.61)+650*cos(f*.76)
        # Same launch ranges, velocity loss, surface rejection and gravity as the runtime pool.
        used=0
        for i in range(8):
            k=f//3-i
            rng=random.Random(7703+k%36)
            age=(f-k*3)/60.
            pt=contact(f,age)
            for j in range(rng.randrange(3,7)):
                vel=Vector((rng.uniform(-105,105),rng.uniform(88,289),rng.uniform(60,203)))
                life=rng.uniform(.15,.34)
                width=rng.uniform(.55,.95)
                tint=rng.random()
                pos=pt+Vector((rng.uniform(-1.5,1.5),0,1.5))+vel*((1-exp(-1.55*age))/1.55)
                pos.z-=465*age*age
                if pos.z<.3 or age>=life or used>=len(sparks):continue
                ob=sparks[used];used+=1
                ob.location=pos;ob.rotation_quaternion=(vel*exp(-age*1.55)-Vector((0,0,930*age))).to_track_quat('Y','Z')
                size=width*(1-.68*age/life)
                ob.scale=(size*.77,size*(7. if j%2==0 else 2.),size*.77)
                ob.material_slots[0].material=hot[0 if tint>.37 and age<.10 else 1 if age<.19 else 2]
        for ob in sparks[used:]:ob.scale=(0,0,0)
        v=[];faces=[];colors=[]
        for i in range(118):
            age=i*.025
            a=contact(f,age);b=contact(f,age+.025)
            rng=random.Random((int(f*2)-i*3)%216)
            for shift_x,radius,ix in [(0,1.26,0),(1.52,.53,1),(-1.58,.45,2),(-2.9,.22,1)]:
                if radius<1 and rng.random()>.65:continue
                if ix==0 and age<.14:ix=3
                elif ix==0 and age<.4:ix=4
                rad=radius*rng.uniform(.76,1.25)
                start=len(v)
                for pt,dx in [(a,-rad),(a,rad),(b,rad),(b,-rad)]:
                    v.append((pt.x+shift_x+dx,pt.y,.13+.009*ix))
                faces.append((start,start+1,start+2,start+3));colors.append(ix)
        mesh.clear_geometry();mesh.from_pydata(v,[],faces)
        for p,c in zip(mesh.polygons,colors):p.material_index=c
        mesh.update()
    bpy.app.handlers.frame_change_pre.append(update)
    update(scene)
