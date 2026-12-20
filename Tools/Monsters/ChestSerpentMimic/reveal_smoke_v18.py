"""Use the project's 64-tile muzzle density cache to preview the Niagara shot impulse in Cycles."""
import bpy,math,random
from mathutils import Vector,Quaternion
from pathlib import Path
DENSITY=Path(__file__).resolve().parents[3]/'SourceAssets/MuzzleSmokeMantaflow20260923/T_MuzzleSmokeMantaflowV14.png'

def ramp(t):
    v=min(1,max(0,t))
    return v*v*(3-2*v)
class Plume:
    def __init__(self,atlas,at,location,velocity,size,opacity,rng,luminance):
        self.at=at+rng.uniform(0,.022)
        self.start=Vector(location)
        self.velocity=Vector(velocity)+Vector([rng.uniform(-22,22) for _ in range(3)])
        self.size=size*rng.uniform(.85,1.16)
        self.life=rng.uniform(.325,.46)
        self.fade=opacity
        self.spin=rng.uniform(-1.4,1.4)
        self.roll=rng.uniform(-.6,.6)
        bpy.ops.mesh.primitive_plane_add(size=1)
        ob=self.obj=bpy.context.object
        ob.visible_shadow=False;ob.visible_glossy=False;ob.visible_diffuse=False
        ob.name='MantaflowShot'
        mat=bpy.data.materials.new('V15 ash')
        mat.use_nodes=True
        nt=mat.node_tree
        nt.nodes.clear()
        node=lambda n:nt.nodes.new('ShaderNode'+n)
        link=nt.links.new
        tc=node('TexCoord')
        tex=[]
        self.offs=[]
        for i in range(2):
            a=node('VectorMath');a.operation='MULTIPLY_ADD'
            link(tc.outputs['UV'],a.inputs[0])
            a.inputs[1].default_value=(.12435,.12435,1)
            self.offs.append(a.inputs[2])
            img=node('TexImage');img.image=atlas;img.interpolation='Linear'
            link(a.outputs[0],img.inputs[0]);tex.append(img)
        mix=node('MixRGB')
        self.frac=mix.inputs[0]
        link(tex[0].outputs[0],mix.inputs[1]);link(tex[1].outputs[0],mix.inputs[2])
        power=node('Math');power.operation='POWER';power.inputs[1].default_value=.78
        link(mix.outputs[0],power.inputs[0])
        fade=node('Math');fade.operation='MULTIPLY';fade.use_clamp=True;self.alpha=fade.inputs[1]
        link(power.outputs[0],fade.inputs[0])
        shade=node('MixShader')
        # A soft floor intersection and spatially varying density match depth-faded game particles.
        world=node('NewGeometry')
        separate=node('SeparateXYZ')
        link(world.outputs['Position'],separate.inputs[0])
        zfade=node('MapRange')
        zfade.interpolation_type='SMOOTHSTEP'
        zfade.inputs[1].default_value=.15
        zfade.inputs[2].default_value=17
        link(separate.outputs[2],zfade.inputs[0])
        turb=node('TexNoise')
        turb.inputs['Scale'].default_value=.067
        turb.inputs['Detail'].default_value=4.
        link(world.outputs['Position'],turb.inputs['Vector'])
        structure=node('MapRange')
        structure.inputs[1].default_value=.27
        structure.inputs[2].default_value=.70
        structure.inputs[3].default_value=.34
        structure.inputs[4].default_value=1.0
        link(turb.outputs['Fac'],structure.inputs[0])
        density=node('Math');density.operation='MULTIPLY'
        link(zfade.outputs[0],density.inputs[0]);link(structure.outputs[0],density.inputs[1])
        weight=node('Math');weight.operation='MULTIPLY'
        link(fade.outputs[0],weight.inputs[0]);link(density.outputs[0],weight.inputs[1])
        link(weight.outputs[0],shade.inputs[0])
        link(node('BsdfTransparent').outputs[0],shade.inputs[1])
        grey=node('Emission');grey.inputs[0].default_value=(.78,.80,.82,1)
        grey.inputs[1].default_value=luminance*rng.uniform(.84,1.14)
        link(grey.outputs[0],shade.inputs[2])
        link(shade.outputs[0],node('OutputMaterial').inputs[0])
        ob.data.materials.append(mat)
    def update(self,t,cam):
        ob=self.obj
        dt=t-self.at;u=dt/self.life
        ob.hide_render=not 0<=u<1
        if ob.hide_render:return
        ob.location=self.start+self.velocity*((1-math.exp(-3.6*dt))/3.6)+Vector((0,0,6*dt*dt))
        ob.rotation_mode='QUATERNION'
        ob.rotation_quaternion=cam.rotation_euler.to_quaternion()@Quaternion((0,0,1),self.roll+self.spin*dt)
        q=ramp(u/.80)
        ob.scale=(self.size*(.72+1.25*q),self.size*(1.3+1.5*q),1)
        self.alpha.default_value=self.fade*1.33*ramp(u/.11)*(1-ramp((u-.25)/.75))
        frame=2+54*u**.88
        self.frac.default_value=frame%1
        for j,off in enumerate(self.offs):
            k=int(frame)+j
            off.default_value=((k%8)/8+.000325,(7-k//8)/8+.000325,0)
def clouds():
    atlas=bpy.data.images.load(str(DENSITY))
    atlas.colorspace_settings.name='Non-Color'
    rng=random.Random(817)
    result=[]
    # t, bilateral separation, forward, height, outward velocity, fore speed, rise, size, opacity, brightness
    for at,side,fore,z,across,fwd,rise,size,alpha,shade in [
      (.028,37,24,45,173,108,86,41,.80,.64),
      (.082,31,-14,18,174,-84,87,48,.91,.39),
      (.16,24,7,17,231,54,85,74,.96,.80),
      (.252,21,-24,14,159,-193,112,74,.96,.30),
      (.306,35,14,18,224,74,81,67,.90,.93),
      (.405,17,-8,42,162,25,166,53,.72,.72)]:
        for sign in (-1,1):
            for i in range(3):
                result.append(Plume(atlas,at,(sign*side+rng.uniform(-6,6),-fore+rng.uniform(-8,8),z+rng.uniform(0,6)),(across*sign,-fwd,rise),size,alpha,rng,shade))
    return result
