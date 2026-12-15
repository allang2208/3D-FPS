"""One unit pressure front. X is forward, UV stores radiance and blue-to-white blend."""
import bpy,math,random
from math import cos,sin,pi
from pathlib import Path

def shell(lod=0):
    # Preserve UV-encoded glow and the radial profile at every distance.
    # Reduce angular samples and streamline subdivisions, never weld ribbons.
    density=(1.,.56,.30)[lod]
    points=[];faces=[];attrs=[]
    def vert(angle,r,depth,power,core):
        points.append((100*depth,100*r*cos(angle),100*r*.67*sin(angle)))
        attrs.append((max(.001,min(.999,power)),max(.001,min(.999,core))))
    def add(phi0,length,steps,depth,radius,width,strength,phase,ripple,profile):
        steps=max(4,round(steps*density))
        offset=len(points)
        n=len(profile)
        for i in range(steps+1):
            t=i/steps
            a=phi0+t*length
            carrier=sin(a*7+phase)*.27+sin(a*19+phase)*.14+sin(a*3-phase)*.45+sin(a*41+phase)*.09
            st=.76+.12*cos(11*a-phase)+.12*sin(5*a+phase)
            if length<6.28:st*=sin(pi*t)**.64
            for pos,glow,core in profile:
                d=depth+width*pos
                r=radius+ripple*carrier+pos*.008
                vert(a,r,d+ripple*carrier*.4,glow*strength*st,core)
                if i and (len(points)-offset-1)%n:
                    k=len(points)-1
                    faces.append((k-n-1,k-1,k,k-n))
    band=[(-1,.001,.01),(-.66,.015,.02),(-.32,.065,.04),(-.16,.15,.18),(-.06,.42,.38),
          (-.019,.87,.83),(0,1.,1.),(.02,.86,.75),(.07,.18,.22),(.23,.012,.04),(.39,.001,.0)]
    fine=[(-1,0,.02),(-.18,.28,.35),(0,.86,1.),(.19,.11,.55),(.59,0,0)]
    # Curved thin wave disk with grazing interference bands and a clear centre.
    start=len(points)
    sectors=(144,80,44)[lod]
    for i in range(sectors+1):
        a=2*pi*i/sectors
        for j in range(33):
            v=j/32
            th=math.radians(33)*v
            gain=.002+.025*v**3+.085*v**10+.04*sum(math.exp(-((v-k)/.021)**2) for k in (.47,.72,.87))
            vert(a,sin(th),cos(th),gain*(.68+.32*sin(a*9+th*16)**2),.075)
            if i and j:
                k=len(points)-1
                faces.append((k-34,k-1,k,k-33))
    add(0,2*pi,192,.839,.545,.16,.98,1,.009,band)
    add(0,2*pi,192,.854,.525,.052,.66,1.8,.009,fine)
    add(0,2*pi,160,.762,.476,.12,.37,.5,.021,band)
    add(0,2*pi,144,.632,.391,.11,.21,2.5,.019,band)
    add(0,2*pi,144,.918,.392,.056,.21,.8,.012,fine)
    rng=random.Random(142)
    # Nested after-rings and fine, broken streamlines run back to the vocal source.
    for n,d in enumerate((.49,.367,.254,.163,.093,.045)):
        add(0,2*pi,84,d,.56*d,.09*d,.18+.018*n,n*.82,.044*d,band)
    for n in range(88):
        a=rng.uniform(0,2*pi)
        lo=rng.uniform(.018,.32)
        hi=rng.uniform(.54,.89)
        w=rng.uniform(.004,.022)
        k=len(points)
        base=rng.uniform(.21,.66)
        segments=(10,6,3)[lod]
        for j in range(segments+1):
            q=j/segments
            d=lo+(hi-lo)*q
            scale=sin(pi*q)**1.35
            for b in (-1,0,1):
                vert(a+.052*sin(d*9+n)+b*w*scale,base*d,d,.105*scale if b==0 else 0,.22)
            if j:
                h=k+j*3
                faces.extend([(h-3,h-2,h+1,h),(h-2,h-1,h+2,h+1)])
    for i in range(25):
        rad=rng.uniform(.425,.575)
        add(rng.random()*2*pi,rng.uniform(.24,1.87),40,.833+(rad-.545)*1.12+rng.uniform(-.04,.04),
            rad,rng.uniform(.02,.06),rng.uniform(.14,.82),rng.uniform(0,6),rng.uniform(.014,.042),fine)
    for i in range(96):
        a=rng.uniform(0,2*pi)
        t=rng.uniform(.51,.97)
        rad=rng.uniform(.50,.71)*t
        w=rng.uniform(.001,.007)
        k=len(points)
        vert(a-w,rad,t,.02,.06)
        vert(a,rad+w,t,.55,.6)
        vert(a+w,rad,t,.05,.15)
        vert(a,rad-.022,t-rng.uniform(.023,.11),.001,0)
        faces.extend([(k,k+1,k+2),(k,k+2,k+3)])
    data=bpy.data.meshes.new('ChoirPressureFront')
    data.from_pydata(points,[],faces)
    data.update()
    uv=data.uv_layers.new(name='UVMap')
    for loop in data.loops:uv.data[loop.index].uv=attrs[loop.vertex_index]
    ob=bpy.data.objects.new('SM_Choir_Sonic',data)
    bpy.context.scene.collection.objects.link(ob)
    return ob

def export(ob,path,lod=0):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    name='SM_Choir_Sonic'+('_LOD%d'%lod if lod else '')+'.fbx'
    bpy.ops.export_scene.fbx(filepath=str(path/name),use_selection=True,object_types={'MESH'},
        global_scale=1.,apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',axis_forward='-Y',axis_up='Z',
        add_leaf_bones=False,bake_anim=False,use_mesh_modifiers=True,mesh_smooth_type='FACE',use_tspace=False)

if __name__=='__main__':
    import os
    source=Path(os.environ['CHOIR_SOURCE'])
    bpy.ops.wm.open_mainfile(filepath=str(source/'Blender'/'Choir_Sonic_V1.blend'))
    for level in (1,2):
        export(shell(level),source/'FBX',level)
