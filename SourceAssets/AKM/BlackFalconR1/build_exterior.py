"""Author the Black Falcon cosmetic surface in the game's AKM reference pose."""
import json
from math import cos, pi, sin
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt


PROJECT = Path(__file__).resolve().parents[3]
ART = (PROJECT / "Content").resolve().parent / "ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R1"
OUT = ART / "Models"
STEM = "SM_AKM_BlackFalcon_Exterior"
COAT, STEEL, POLY = "BF_Coat", "BF_Steel", "BF_Polymer"
C = .08
TAU = 2*pi
FINISH = {}
GROUP = None


def material(name, files):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    bsdf = tree.nodes.get("Principled BSDF")
    def tex(key, colour=True):
        path=ART/"Surface"/files[key]
        image=bpy.data.images.load(str(path),check_existing=True)
        image.colorspace_settings.name="sRGB" if colour else "Non-Color"
        image.pack()
        node=tree.nodes.new("ShaderNodeTexImage")
        node.image=image
        node.label=key
        return node.outputs["Color"]
    tree.links.new(tex("BaseColor"),bsdf.inputs["Base Color"])
    channels=tree.nodes.new("ShaderNodeSeparateColor")
    tree.links.new(tex("ORM",False),channels.inputs[0])
    tree.links.new(channels.outputs["Green"],bsdf.inputs["Roughness"])
    tree.links.new(channels.outputs["Blue"],bsdf.inputs["Metallic"])
    normal=tree.nodes.new("ShaderNodeNormalMap")
    tree.links.new(tex("NormalGL",False),normal.inputs["Color"])
    tree.links.new(normal.outputs["Normal"],bsdf.inputs["Normal"])
    colours={COAT:(.027,.034,.043),STEEL:(.042,.050,.057),POLY:(.017,.018,.020)}
    mat.diffuse_color=(*colours[name],1)
    return mat


def collection(name):
    global GROUP
    GROUP=bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(GROUP)


def local(p):
    return (p[0]*.01,-p[1]*.01,p[2]*.01)


def make(name, points, polygons, mats, width=0, weighted=True):
    if isinstance(mats,str): mats=[mats]*len(polygons)
    slots=list(dict.fromkeys(mats))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata([local(p) for p in points],[],polygons)
    for n in slots:mesh.materials.append(FINISH[n])
    for f,n in zip(mesh.polygons,mats):f.material_index=slots.index(n)
    bm=bmesh.new();bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00000025)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(mesh);bm.free()
    obj=bpy.data.objects.new(name,mesh)
    GROUP.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    if width:
        bevel=obj.modifiers.new("Rolled highlight", "BEVEL")
        bevel.width=width*.01
        bevel.segments=3
        bevel.limit_method="ANGLE"
        bevel.angle_limit=.38
        bevel.harden_normals=True
        bpy.ops.object.modifier_apply(modifier=bevel.name)
    # A consistent planar atlas frequency gives tiny fasteners and large
    # panels the same finish grain. Each face is addressed in a tiling space.
    mesh=obj.data
    uv=mesh.uv_layers.new(name="FinishUV")
    for f in mesh.polygons:
        normal=f.normal
        primary=max(range(3),key=lambda axis:abs(normal[axis]))
        axes=((1,2),(0,2),(1,0))[primary]
        for loop in f.loop_indices:
            p=mesh.vertices[mesh.loops[loop].vertex_index].co
            uv.data[loop].uv=(p[axes[0]]*10.,p[axes[1]]*10.)
    if weighted and width:
        for f in mesh.polygons:f.use_smooth=True
        normals=obj.modifiers.new("Machined face normals","WEIGHTED_NORMAL")
        normals.keep_sharp=True
        normals.weight=60
        bpy.ops.object.modifier_apply(modifier=normals.name)
    return obj


def prism(name,ring0,ring1,mat,width=0):
    count=len(ring0)
    faces=[tuple(reversed(range(count))),tuple(range(count,2*count))]
    faces += [(i,(i+1)%count,(i+1)%count+count,i+count) for i in range(count)]
    return make(name,[*ring0,*ring1],faces,mat,width)


def plate(name,poly,side,back,front,mat,width=0):
    return prism(name,[(C+side*back,y,z) for y,z in poly],
                 [(C+side*front,y,z) for y,z in poly],mat,width)


def loft(name,stations,mat,width=0):
    n=len(stations[0][1])
    pts=[(C+x,y,z) for y,ring in stations for x,z in ring]
    faces=[tuple(reversed(range(n))),tuple(range(len(pts)-n,len(pts)))]
    for s in range(len(stations)-1):
        faces.extend((s*n+j,s*n+(j+1)%n,(s+1)*n+(j+1)%n,(s+1)*n+j) for j in range(n))
    return make(name,pts,faces,mat,width)


def upper_cover():
    stations=[(-9.30,5.28,5.53,1.97),(-8.36,5.28,7.03,2.07),
              (-6.77,5.28,8.42,2.13),(-4.10,5.30,9.34,2.17),
              (-3.48,5.32,9.43,2.17),(10.24,5.43,9.49,2.17),
              (15.94,5.76,9.43,2.11),(16.68,6.02,9.25,2.04)]
    def ring(lo,hi,w):
        d=hi-lo
        side=[(w-.15,lo),(w,lo+.08*d),(w,lo+.26*d),
              (w-.14,lo+.31*d),(w-.19,lo+.48*d),
              (w-.77,hi-.075*d),(w-1.02,hi)]
        return side+[(-x,z) for x,z in reversed(side)]
    loft("Upper cover • three long folded planes",[(y,ring(lo,hi,w)) for y,lo,hi,w in stations],COAT,.043)
    # The broad lower flanks frame the donor's magazine, trigger and grip.
    outline=[(-9.27,1.10),(-9.51,1.43),(-9.54,4.72),(-8.98,5.38),
             (-6.88,5.57),(-1.12,5.92),(4.15,6.02),(9.36,5.89),
             (12.57,5.73),(16.87,6.02),(19.34,5.85),(20.07,5.12),
             (20.08,2.11),(18.97,1.54),(14.75,1.42),
             (13.81,1.08),(2.05,1.00),(.88,.91),(-6.92,.93)]
    for side in (-1,1):
        plate("Receiver • pressed graphite flank "+str(side),outline,side,1.81,2.07,COAT,.065)
        plate("Receiver • upper return seam "+str(side),
              [(-8.30,5.36),(-6.44,5.54),(2.30,5.86),(10.48,5.77),(12.10,5.61),
               (2.42,5.71),(-6.14,5.44),(-8.27,5.27)],side,2.06,2.105,STEEL,.017)
        plate("Receiver • lower pressed return "+str(side),
              [(-8.66,1.11),(-6.72,.975),(.94,.963),(2.37,1.12),(12.45,1.18),
               (12.04,1.30),(2.42,1.25),(.88,1.10),(-6.70,1.12),(-8.66,1.24)],
              side,2.055,2.095,STEEL,.012)
        # Paired drawn recesses and the stepped die line in the reference flank.
        plate("Receiver • shallow oval press "+str(side),capsule(11.48,3.24,2.48,.78),side,2.05,2.103,STEEL,.044)
        plate("Receiver • inset bed "+str(side),capsule(11.48,3.24,2.08,.46),side,2.09,2.122,POLY,.025)
        plate("Receiver • inset floor "+str(side),capsule(11.48,3.24,1.64,.255),side,2.115,2.135,COAT,.014)
    lengthwise=[(-3.52,3.60),(-3.01,4.08),(-2.26,4.02),(3.53,4.28),(7.46,4.89),
                (11.17,5.26),(13.38,5.67),(13.71,5.46),(11.67,4.89),(7.64,4.48),
                (3.70,3.75),(-2.21,3.40),(-2.92,3.21)]
    plate("Receiver • swept stamped rib",lengthwise,1,2.075,2.28,COAT,.045)
    disc("Receiver • stamped pivot trim",1,-2.80,3.65,.63,2.26)
    for side in (-1,1):
        for i,(y,z,r) in enumerate([(-7.95,2.28,.245),(-5.79,4.52,.177),(-.30,1.76,.19),
                                       (5.77,2.10,.205),(13.47,1.95,.16),(15.29,5.21,.33),
                                       (18.45,4.40,.198)]):
            disc("Receiver • matte dimple "+str(side)+"/"+str(i),side,y,z,r,2.067)
    # Low stepped crown tapers out before the independently animated rear leaf.
    crest=[(-5.82,8.81),(-3.95,9.415),(15.7,9.47),(16.25,9.38),
           (16.2,9.48),(15.79,9.565),(-3.93,9.53),(-5.82,8.93)]
    prism("Cover • blued crown edge",[(-.84,y,z) for y,z in crest],[(1.0,y,z) for y,z in crest],STEEL,.025)
    for n in range(15):
        y=-3.70+n*1.26
        crown_tile("Cover • satin crest",n,y,y+.82,9.50+min(.05,(y+4)*.004),.81,.21)


def capsule(y,z,width,height,steps=9):
    radius=height*.5
    straight=max(0,width*.5-radius)
    if straight<.0001:
        return [(y+radius*cos(a*TAU/(2*steps)),z+radius*sin(a*TAU/(2*steps))) for a in range(2*steps)]
    pts=[]
    for anchor,angle in ((straight,-pi/2),(-straight,pi/2)):
        pts.extend((y+anchor+radius*cos(angle+pi*i/steps),z+radius*sin(angle+pi*i/steps)) for i in range(steps+1))
    return pts


def inside(p,poly):
    x,y=p
    flag=False
    for a,b in zip(poly,poly[1:]+poly[:1]):
        if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:
            flag=not flag
    return flag


def disc(name,side,y,z,r,face):
    # A blind stepped mark with a polygonal floor. All pocket floors are sealed.
    count=24
    profile=[(.84,-.013),(1.,.012),(.94,.057),(.75,.082),(.51,.074),(.40,.035)]
    verts=[]
    for rr,d in profile:
        verts.extend((C+side*(face+d),y+r*rr*cos(TAU*i/count),z+r*rr*sin(TAU*i/count)) for i in range(count))
    verts.append((C+side*(face+.035),y,z))
    faces=[tuple(range(count-1,-1,-1))];materials=[POLY]
    for j in range(len(profile)-1):
        for i in range(count):
            faces.append((j*count+i,j*count+(i+1)%count,(j+1)*count+(i+1)%count,(j+1)*count+i))
            materials.append(STEEL if j in (1,2,4) else COAT)
    for i in range(count):
        faces.append(((len(profile)-1)*count+i,(len(profile)-1)*count+(i+1)%count,len(verts)-1));materials.append(POLY)
    make(name,verts,faces,materials)


def crown_tile(prefix,n,a,b,z,w,h):
    ring=[(w-.13,0),(w,.04),(w-.025,h*.43),(w-.145,h),
          (-w+.145,h),(-w+.025,h*.43),(-w,.04),(-w+.13,0)]
    loft(prefix+" "+str(n+1).zfill(2),[(a,[(x*.91,z+t*.58) for x,t in ring]),
        (a+.10,[(x,z+t) for x,t in ring]),(b-.10,[(x,z+t) for x,t in ring]),
        (b,[(x*.91,z+t*.58) for x,t in ring])],COAT,.024)


def interpolate(y,curve):
    for (a,za),(b,zb) in zip(curve,curve[1:]):
        if y<=b:return za+(zb-za)*max(0,(y-a)/(b-a))
    return curve[-1][1]


FORE=[(20.05,7.44),(21.20,7.66),(24.56,7.83),(25.28,8.15),
      (35.9,8.12),(45.4,8.04),(51.7,7.98),(52.82,7.62)]
SOLE=[(20.05,1.54),(21.20,1.34),(30.20,1.32),(40.60,1.53),(51.70,1.82),(52.82,2.09)]
ROOF=[(20.05,6.75),(24.45,6.90),(24.74,9.38),(25.15,9.70),
      (35.75,9.53),(36.72,9.49),(51.95,9.26),(52.82,8.82)]
WIDTH=2.66


def vent_panel(side):
    top=lambda y:interpolate(y,FORE)
    bot=lambda y:interpolate(y,SOLE)+.77
    outer=[(y,bot(y)) for y,_ in SOLE]+[(y,top(y)) for y,_ in reversed(FORE)]
    slots=[]
    for n,y in enumerate([25.78,31.67,37.57,43.47,49.30]):
        slots.append((y,5.55,3.74 if n<4 else 3.35,1.06,"window"))
    for y in (23.18,29.02,34.93,40.85,46.75,50.9):
        slots.append((y,3.49,2.43 if y<50 else 1.65,.60,"slit"))
    for y in (24.39,30.31,36.22,42.14,48.06):
        slots.append((y,7.08,.57,.57,"hole"))
    contours=[capsule(y,z,w,h,12 if kind=="hole" else 10) for y,z,w,h,kind in slots]
    loops=[outer,*contours]
    coords=[]
    segments=[]
    for loop in loops:
        off=len(coords);coords.extend(Vector(p) for p in loop)
        segments.extend((off+i,off+(i+1)%len(loop)) for i in range(len(loop)))
    pts,_,tri,_,_,_=delaunay_2d_cdt(coords,segments,[],0,1e-7)
    verts=[(C+side*WIDTH,v.x,v.y) for v in pts]
    faces=[];mats=[]
    for ids in tri:
        c=sum((pts[i] for i in ids),Vector((0.,0.)))/len(ids)
        if inside(c,outer) and not any(inside(c,p) for p in contours):
            faces.append(tuple(ids));mats.append(COAT)
    def detail_row(rows,labels,closed=False):
        prev=None
        for k,(x,ring) in enumerate(rows):
            off=len(verts);verts.extend((C+side*x,y,z) for y,z in ring)
            if prev is not None:
                for i in range(len(ring)):
                    j=(i+1)%len(ring)
                    faces.append((prev+i,prev+j,off+j,off+i));mats.append(labels[k-1])
            prev=off
        if closed:
            faces.append(tuple(prev+i for i in range(len(rows[-1][1]))));mats.append(POLY)
    # A rolled finish edge, dark side wall, asymmetric catch-light and a
    # textured polymer floor give each blind aperture depth at shallow angles.
    for (y,z,w,h,kind),loop in zip(slots,contours):
        steps=12 if kind=="hole" else 10
        lip=.068 if kind=="window" else .040
        floor=2.206 if y<36.25 else 2.02
        if kind=="hole": floor=2.258
        rows=[(WIDTH,loop),
              (WIDTH-.045,capsule(y,z,w-lip*1.45,h-lip*1.45,steps)),
              (floor+.048,capsule(y,z-.035,w-lip*1.9,h-lip*1.9,steps)),
              (floor,capsule(y,z-.035,w-lip*2.16,h-lip*2.16,steps))]
        detail_row(rows,[COAT,STEEL,POLY],True)
    detail_row([(WIDTH,outer),(WIDTH-.88,outer)],[STEEL])
    verts.extend((C+side*(WIDTH-.88),y,z) for y,z in outer)
    # Rear-facing plane closes the slab behind all recessed details.
    faces.append(tuple(range(len(verts)-len(outer),len(verts))));mats.append(POLY)
    make("Fore • recessed side skin "+str(side),verts,faces,mats)


def front():
    # Face caps and edge rails are authored independently of the dark cavity
    # floors, with a tapered back shoulder over the stock game handguard.
    stations=sorted({k for curve in (FORE,SOLE,ROOF) for k,_ in curve})
    def rings(y):
        z=interpolate(y,SOLE)
        s=interpolate(y,FORE)
        h=interpolate(y,ROOF)
        bottom=[(WIDTH-.22,z+.79),(WIDTH,z+.77),(WIDTH-.12,z+.47),(WIDTH-.64,z+.07),
                (WIDTH-.89,z),(-WIDTH+.89,z),(-WIDTH+.64,z+.07),(-WIDTH+.12,z+.47),
                (-WIDTH,z+.77),(-WIDTH+.22,z+.79)]
        if y<24.70:
            shoulder=[(WIDTH,s),(WIDTH-.12,s+.16),(2.12,s+.34),(1.71,s+.28),(1.50,h),
                      (-1.50,h),(-1.71,s+.28),(-2.12,s+.34),(-WIDTH+.12,s+.16),(-WIDTH,s)]
        else:
            shoulder=[(WIDTH,s),(WIDTH-.08,s+.17),(2.24,h-.32),(1.67,h-.073),(1.32,h),
                      (-1.32,h),(-1.67,h-.073),(-2.24,h-.32),(-WIDTH+.08,s+.17),(-WIDTH,s)]
        shoulder.extend([(-WIDTH+.20,s-.015),(WIDTH-.20,s-.015)])
        return bottom,shoulder
    loft("Fore • bevelled lower closing channel",[(y,rings(y)[0]) for y in stations],COAT,.020)
    loft("Fore • folded upper shoulder",[(y,rings(y)[1]) for y in stations],COAT,.026)
    for side in (-1,1):
        vent_panel(side)
        for n,(y,z,r) in enumerate([(21.20,3.21,.36),(21.37,6.72,.24),(51.93,6.77,.19)]):
            disc("Fore • end boss "+str(side)+"/"+str(n),side,y,z,r,WIDTH)
        tail=[(19.58,1.85),(20.02,1.57),(21.12,1.58),(21.05,2.25),(20.96,6.54),
              (20.64,7.46),(19.90,7.42),(19.51,6.83)]
        plate("Fore • swept receiver transition "+str(side),tail,side,2.025,2.63,COAT,.063)
    def endcap(y):
        z=interpolate(y,SOLE);s=interpolate(y,FORE);h=interpolate(y,ROOF)
        return [(WIDTH-.65,z+.11),(WIDTH-.055,z+.77),(WIDTH-.055,s-.035),
                (2.21,h-.35),(1.39,h-.035),(-1.39,h-.035),(-2.21,h-.35),
                (-WIDTH+.055,s-.035),(-WIDTH+.055,z+.77),(-WIDTH+.65,z+.11)]
    # This solid front fascia surrounds the visible game barrel silhouette; the
    # inner dark face reads under its bevel without exposing original wood.
    loft("Fore • forward sealed fascia",[(52.38,endcap(52.38)),(52.82,endcap(52.82))],STEEL,.044)
    # Shallow, closed decorative transition; the barrel on the donor remains
    # visible in front of it.
    def rim(r):
        return [(r*cos(i*TAU/32),5.10+r*sin(i*TAU/32)) for i in range(32)]
    loft("Fore • satin front transition",[(52.76,rim(1.54)),(52.94,rim(1.54)),
        (53.08,rim(1.37)),(53.20,rim(1.30))],COAT,.021)
    for i in range(22):
        y=25.12+1.24*i
        z=interpolate(y+.40,ROOF)-.013
        crown_tile("Fore • narrow divided top spine",i,y,y+.77,z,.91,.205)
    # Inset lower grip texture on the two outward-facing bottom bevels.
    for side in (-1,1):
        y0,y1=22.66,41.48
        verts=[]
        for y in (y0,y0+.46,y1-.52,y1):
            off=interpolate(y,SOLE)
            thin=.64 if y in (y0,y1) else 1.
            for f in (0.,1.):
                x=2.10+(.12+f*.275)*thin
                verts.append((C+side*x,y,off+.04+(x-(WIDTH-.64))*.78))
        tris=[]
        for j in range(3):tris.append((2*j,2*j+1,2*j+3,2*j+2))
        make("Fore • polymer lower bevel inlay "+str(side),verts,tris,POLY)


def run():
    OUT.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    surface=json.loads((ART/"Surface/surface.json").read_text(encoding="utf8"))["sets"]
    for name in (COAT,STEEL,POLY): FINISH[name]=material(name,surface[name])
    collection("01 • Folded receiver and cover")
    upper_cover()
    collection("02 • Contoured ventilated fore shell")
    front()
    objects=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"AKM_BlackFalcon_R1_Master.blend"))
    bpy.ops.object.join()
    body=bpy.context.view_layer.objects.active
    body.name=body.data.name=STEM
    triangulate=body.modifiers.new("Game triangles","TRIANGULATE")
    triangulate.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=triangulate.name)
    bpy.ops.export_scene.fbx(filepath=str(OUT/(STEM+".fbx")),use_selection=True,
        object_types={"MESH"},axis_forward="-Y",axis_up="Z",apply_unit_scale=True,
        mesh_smooth_type="FACE",use_tspace=True,bake_anim=False,path_mode="STRIP")
    bpy.ops.export_scene.gltf(filepath=str(OUT/(STEM+".glb")),export_format="GLB",use_selection=True,
        export_texcoords=True,export_normals=True,export_tangents=True,export_animations=False,
        export_cameras=False,export_lights=False)
    record={"mesh":STEM,"fbx":STEM+".fbx","glb":STEM+".glb","master":"AKM_BlackFalcon_R1_Master.blend",
            "reference":"../Reference/UserReference.png","frame":"SovietFab WPN_root, same neutral frame as AKMRedRidge",
            "source_axis":{"x":"lateral","y":"rearward","z":"up"},
            "blender_from_ue_visual_root":"(x,-y,z)*0.01","import_uniform_scale":1.0,"ue_fbx_uniform_scale":1.0,
            "convert_scene":True,"convert_scene_unit":True,"force_front_x_axis":False,
            "material_slots":[m.name for m in body.data.materials],"pbr_source":"../Surface/surface.json",
            "uv":"projected repeating UV; 10 cycles per Blender unit",
            "editable_components":len(objects),"triangles":len(body.data.polygons),
            "visual_details":{"main_windows_per_side":5,"lower_recesses_per_side":6,"upper_round_insets_per_side":5,
              "cavities":"individually closed polymer floors with blued steel sidewalls",
              "upper":"long folded receiver with separate stepped crown and projected soft edges",
              "factory_sight_clearance":"stock sights remain visible at both ends of the spine"},
            "presentation":"external cosmetic hull, no armature, collision or firing logic",
            "symmetry":"the unseen flank is interpreted from the visible finish and the native game receiver"}
    temp=OUT/"mesh.json.tmp"
    temp.write_text(json.dumps(record,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    temp.replace(OUT/"mesh.json")
    print("BLACK_FALCON_EXTERIOR_READY",record["triangles"],record["editable_components"],flush=True)


if __name__=="__main__":run()
