"""Closed return walls. Units in solved UE centimetres. The two visible faces
follow the existing clipped surface; all overlap occurs inside the hedge."""
from pathlib import Path
from math import sin,cos,pi,tan,ceil,hypot
import bpy,bmesh,json,os
from mathutils import Vector
src=Path(os.getenv('HM_SOURCE','F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze'))/'PlanA52'
dest=src/'Meshes';dest.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
kit={}
def arc(x,y,r,a,b,n=12):
    return [(x+r*cos((a+(b-a)*i/n)*pi/180),y+r*sin((a+(b-a)*i/n)*pi/180)) for i in range(n+1)]
def span(points):
    out=[]
    for (x,y),(u,v) in zip(points,points[1:]+points[:1]):
        n=max(1,ceil(hypot(u-x,v-y)/21.))
        out.extend([(x+(u-x)*j/n,y+(v-y)*j/n) for j in range(n)])
    return out
def emit(piece,key,profile,pivot=0.,bottom=-45.,top=960.,dual=True):
    name='SM_HM_A52_'+piece
    bm=bmesh.new();anchors={}
    for hand in ([1,-1] if dual else [1]):
        P=span(profile)
        L=len(P);levels=max(2,ceil((top-bottom)/21))
        layers=[]
        for i in range(levels+1):
            z=bottom+(top-bottom)*i/levels
            ring=[]
            for j,(x,y) in enumerate(P):
                v=bm.verts.new(((x-pivot)*.01,-hand*y*.01,z*.01));ring.append(v)
                # Pin interfaces and all horizontal ends, but retain real leaf relief between them.
                ends=min(hypot(x-profile[0][0],y-profile[0][1]),hypot(x-profile[-1][0],y-profile[-1][1]))
                if key=='wall_dock46':ends=min(abs(x-80.),abs(y-320.))
                if key=='wall_partition52':ends=160.-abs(y)
                anchors[v]=max(0.,min(1.,ends/36.,(z-bottom)/28.,(top-z)/28.))
            layers.append(ring)
        for prev,nxt in zip(layers,layers[1:]):
            for j in range(L):
                k=(j+1)%L
                bm.faces.new((prev[j],prev[k],nxt[k],nxt[j]))
        for side in (layers[0],layers[-1]):
            cap=bm.faces.new(side)
            bmesh.ops.triangulate(bm,faces=[cap])
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    for f in bm.faces:f.smooth=True
    for e in bm.edges:e.smooth=e.is_manifold and e.calc_face_angle(0.)<.64
    uv0=bm.loops.layers.uv.new('StoneScale')
    uv1=bm.loops.layers.uv.new('ReliefPin')
    for f in bm.faces:
        for lp in f.loops:
            p=lp.vert.co
            lp[uv0].uv=(.42*(p.x if abs(f.normal.y)>.73 else p.y),.42*(p.z if abs(f.normal.z)<.7 else p.x))
            lp[uv1].uv=(anchors[lp.vert],0.)
    me=bpy.data.meshes.new(name)
    bm.to_mesh(me);bm.free();me.update()
    me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
    me.materials.append(bpy.data.materials.get('Hedge') or bpy.data.materials.new('Hedge'))
    ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob)
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
    bpy.ops.export_scene.fbx(filepath=str(dest/(name+'.fbx')),use_selection=True,apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',axis_forward='-Z',axis_up='Y',mesh_smooth_type='FACE',
        use_mesh_modifiers=True,add_leaf_bones=False,bake_anim=False,path_mode='STRIP')
    me.calc_loop_triangles()
    kit[key]=dict(name=name,pivot=pivot,triangles=len(me.loop_triangles),profile=profile)
    ob.location.x=pivot*.01
    return ob

# The apothem of the existing clipped twelve-sided garden is 1280 - 15.7.
# Intersect it with the corridor plane. Join the two tangents with a 78 cm radius.
a=pi/6
inner=265.-15.7
face=1280.-15.7
meet=(face-sin(a)*inner)/cos(a)
r=78.
x=meet+r*tan(a)
# The old first and last corridor caps are replaced, including their back walls.
# Both ends of the new wall use a shallow, recessed tongue under adjacent cladding.
camp=[(1079.,672.),(1074.95,666.75)]+arc(x,inner+r,r,210,270)+arc(2125.7,319.3,70.,270,360)
camp+=[(2195.7,634.3),(2204.,639.),(2204.,764.),(2020.,764.),(2020.,425.),
       (1440.,425.),(1440.,704.),(1234.,765.)]
emit('CampThroat','camp_throat52',camp,1280.)
# From the warm-up room to the docking datum. No freestanding end panel.
exit_strip=[(3957.,640.),(3964.3,634.3)]+arc(4034.3,319.3,70.,180,270)
exit_strip+=[(4580.,inner),(4589.,inner+5.),(4589.,423.),(4140.,425.),(4140.,764.),(3957.,764.)]
emit('ExitThroat','exit_throat52',exit_strip,3980.)
# In portal space X grows backwards into the fixed corridor. The quarter
# turn is tangent to the hub plane and reaches the actual 249.3 cm return.
dock=[(-11.,334.),(-15.7,320.)]+arc(55.,320.,70.7,180,270)[1:]
dock+=[(80.,inner),(80.,433.),(4.,433.)]
ob=emit('Dock','wall_dock46',dock,0.,-45.,960.)
ob.location.x=46.6;ob.rotation_euler.z=pi
# A room and a bend can share a grid edge outside the intended two-cell aperture.
# Fit a (fully closed) thin hedge on that line instead of putting a 160 cm block in the lane.
partition=[(-15.7,-160.),(-15.7,160.),(15.7,160.),(15.7,-160.)]
ob=emit('Boundary','wall_partition52',partition,0.,-6.,960.,False)
ob.location.y=12.
(src/'kit.json').write_text(json.dumps(kit,indent=2),encoding='utf8')
bpy.ops.wm.save_as_mainfile(filepath=str(src/'HM52_GateReturns.blend'),compress=True)
print('HM52 exports',[(k,v['triangles']) for k,v in kit.items()])
