"""Rebuild the layered skin and the visible folds of the Black Falcon art prop."""
import hashlib
import importlib.util
import json
from math import cos, exp, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt


HERE = Path(__file__).resolve().parent
AKM = HERE.parents[1]


def module_at(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


r = module_at("bf_production_mesh", AKM / "BlackFalconR1/build_exterior.py")
a = module_at("bf_photo_space", AKM / "BlackFalconR3/Geometry/build.py")
ART = r.ART.parent
OUT = ART / "R4/Body"
SOURCE = ART / "R3/PocketFinish/AKM_BlackFalcon_R3_PocketFinish_Master.blend"
REF = a.REF
BAND = "BF_ForeBand"
LINER = "BF_Liner"
STEPS = sorted({60,61.5,64,69,72,76,80,81.5,83,86,89,92,96,99,101,104,106,109,112,115,
                118,124,136,143,148,170,178,190,204,220,226,235,242,252,260,275,294,305,
                318,328,337,343,352,361,365,370,375,381,385,389,392,395,397,398.5,400})
Y, Z, pick = a.yof, a.zof, r.interpolate


def interp(knots):
    return lambda u: pick(u, knots)


width = interp([(60,2.67),(62,2.70),(72,2.68),(93,2.64),(138,2.61),(226,2.56),
                (315,2.52),(376,2.49),(389,2.46),(394,2.40),(397,2.29),(400,1.91)])
shoulder = interp([(60,137.2),(64,137.9),(72,139.4),(85,142.0),(100,143.5),(113,144.3),(133,143.3),
                   (144,141.0),(182,140.4),(290,141.4),(319,142.1),(328,140.4),
                   (346,140.8),(361,144.7),(378,149.6),(389,154.8),(395,159.0),(400,162)])
upper_break = interp([(60,151.4),(90,152.7),(130,152.4),(230,152.8),(315,153.4),
                      (350,153.9),(380,156.3),(393,159.9),(400,163.2)])
flank_top = interp([(60,161),(110,162.25),(230,162.35),(329,162.80),(380,163.0),(400,166.)])
flank_foot = interp([(60,177.5),(75,177.7),(89,181),(140,180.35),(270,180.55),
                     (380,181.1),(394,181.2),(400,179.5)])
lower_fold = interp([(60,181.8),(75,182.2),(83,182.7),(89,187.8),(115,188.4),(225,188.65),
                     (319,189.0),(377,189.15),(389,188.8),(396,186.8),(400,182.6)])
bottom = interp([(60,196.8),(68,197.4),(76,199.5),(83,199.8),(90,201.0),(100,200.0),
                 (107,198.75),(220,199.0),(275,198.7),(379,198.95),(388,198.5),
                 (393,196.0),(397,189.5),(400,185.1)])


def surface(u, v):
    w = width(u)
    face_width=pick(u,[(60,.058),(65,.11),(81,.39),(100,.47)])
    upper=upper_break(u)
    samples = [(shoulder(u), w-face_width), (upper, w-.146), (upper+.59,w-.150),
               (upper+1.25,w-.163),(flank_top(u), w-.036),
               (flank_foot(u), w+.004), (lower_fold(u)-.75, w-.060),
               (lower_fold(u), w-.112), (bottom(u), w-.56)]
    return pick(v, samples)


def body_panel(sign, title, first, last, top, bottom_edge, at_width, holes, face_mat,
               thickness, detail=(), lip_finish=None, edge_tone=None):
    """Pierced outer laminate, with a short edge return and open sight through every cell."""
    stations = sorted({first,last,*[u for u in STEPS if first < u < last]})
    outline = [(u,top(u)) for u in stations] + [(u,bottom_edge(u)) for u in reversed(stations)]
    apertures = [(kind,*a.pocket(kind,mark)) for kind,mark in holes]
    loops = [outline,*[x[2] for x in apertures]]
    coords, constraints = [], []
    for loop in loops:
        start = len(coords)
        coords.extend(Vector(uv) for uv in loop)
        constraints.extend((start+j,start+(j+1)%len(loop)) for j in range(len(loop)))
    for u in stations:
        for v in [f(u) for f in detail]:
            if top(u)+.05 < v < bottom_edge(u)-.05 and not any(r.inside((u,v),q) for _,_,q in apertures):
                coords.append(Vector((u,v)))
    xy,_,tris,_,_,_ = delaunay_2d_cdt(coords,constraints,[],0,1.e-6)
    def point(u,v,d=0.):
        return (r.C+sign*(at_width(u,v)-d),Y(u),Z(v))
    vertices = [point(*p) for p in xy]
    vertices += [point(*p,thickness) for p in xy]
    faces, mats = [], []
    def face(indices, mat):
        faces.append(indices)
        mats.append(mat)
    for triangle in tris:
        uv = sum((xy[i] for i in triangle),Vector((0.,0.)))/len(triangle)
        if r.inside(uv,outline) and not any(r.inside(uv,q) for _,_,q in apertures):
            face(tuple(triangle),face_mat)
            face(tuple(i+len(xy) for i in reversed(triangle)),edge_tone or BAND)
    def connect(old,new,size,mat):
        for i in range(size):
            j=(i+1)%size
            face((old+i,old+j,new+j,new+i),mat)
    start = len(vertices)
    for d in (0., thickness):
        vertices.extend(point(u,v,d) for u,v in outline)
    connect(start,start+len(outline),len(outline),face_mat)
    for kind,(cx,cy),loop in apertures:
        wx=max(u for u,v in loop)-min(u for u,v in loop)
        wh=max(v for u,v in loop)-min(v for u,v in loop)
        rounding = .36 if kind=='main' else (.20 if kind=='round' else .25)
        last_ring=None
        for inset,d,mat in ((0.,0.,face_mat),(rounding,.030,lip_finish or face_mat),
                            (rounding+.07,thickness-.02,edge_tone or BAND),(0.,thickness,edge_tone or BAND)):
            ring=len(vertices)
            for u,v in loop:
                vertices.append(point(cx+(u-cx)*(1-2*inset/wx),cy+(v-cy)*(1-2*inset/wh),d))
            if last_ring is not None:
                connect(last_ring,ring,len(loop),mat)
            last_ring=ring
    obj=r.make("R4 "+title+(" / R" if sign>0 else " / L"),vertices,faces,mats,weighted=False)
    obj["visible_cells"]=len(apertures)
    # The broad skin has a shallow longitudinal curve. Subpixel triangles in
    # that curve use its analytic surface normal to keep highlights continuous.
    mesh=obj.data
    loop_normals=[c.vector.copy() for c in mesh.corner_normals]
    for f in mesh.polygons:
        if f.normal.x*sign < .52:
            continue
        for li in f.loop_indices:
            co=mesh.vertices[mesh.loops[li].vertex_index].co
            u=80+(-co.y*100-a.BACK)/a.FREQ
            v=199-(co.z*100-1.36)/.098
            if abs(sign*(co.x*100-r.C)-at_width(u,v))>.009:
                continue
            # Each folded panel has its own tangent right up to the fold.
            # Averaging its boundary into the next panel turns the real crease
            # into a swollen highlight across the full width of the flank.
            vs=max(top(u)+.06,min(bottom_edge(u)-.06,v))
            du=(at_width(u+.035,vs)-at_width(u-.035,vs))/(.07*a.FREQ)
            dz=(at_width(u,vs-.035)-at_width(u,vs+.035))/.00686
            n=Vector((sign,du,-dz)).normalized()
            if n.dot(f.normal)>.58:
                f.use_smooth=True
                loop_normals[li]=n
    mesh.normals_split_custom_set(loop_normals)
    return obj


def liners():
    """A continuous folded decorative veil, kept separate from the face skin."""
    horizontal = [(60,2.05),(78,2.07),(112,2.015),(153,1.951),(181,1.885),(220,1.82),
                  (233,1.70),(249,1.20),(265,1.28),(277,1.44),(288,1.67),(295,1.81),
                  (300,1.86),(308,1.86),(315,1.80),(324,1.63),(336,1.35),(347,1.15),
                  (371,1.15),(400,1.05)]
    stations = sorted(set(STEPS)|{u for u,_ in horizontal}|{130,151,164,188,208,237,253,268,284,300,326,341,359})
    curves=[]
    for u in stations:
        w=pick(u,horizontal)
        # The shallow central convexity falls away below the lowest row.
        wave=.035*sin(u*.061)
        outer=[(w-.080,151.5),(w+.012,158.8),(w+.031+wave,166.4),
               (w+.016+wave,170.8),(w-.104+wave,176.1),(w-.275,181.6),
               (w-.405,187.2),(w-.48,192.7),(w-.57,197.5),(w-.69,198.6)]
        # The veil tucks inside the short final nose so its rectangular
        # source silhouette cannot extend through the terminal bevel.
        top_v=max(151.5,shoulder(u)+1.3)
        end_v=min(198.6,bottom(u)-.42)
        ring=[(x,Z(top_v+(v-151.5)*(end_v-top_v)/(198.6-151.5))) for x,v in outer]
        curves.append((Y(u),ring+[(-x,z) for x,z in reversed(ring)]))
    veil=r.loft("R4 independent blue-black folded inner veil",curves,LINER,.013)
    normals=[c.vector.copy() for c in veil.data.corner_normals]
    for face in veil.data.polygons:
        if abs(face.normal.x)<.74:continue
        face.use_smooth=True
        for li in face.loop_indices:
            vertex=veil.data.vertices[veil.data.loops[li].vertex_index]
            n=vertex.normal
            if n.dot(face.normal)>.75:
                normals[li]=face.normal.lerp(n,.86).normalized()
    veil.data.normals_split_custom_set(normals)
    for side in (-1,1):
        # Broken reflected arcs seen behind the first window and a quieter
        # vertical streak toward the nose. These are folds of the prop liner.
        for idx,(shape,profile,shift) in enumerate((
            ([(136,175.7),(138.8,170.5),(141.5,166.0),(148.8,164.5),(157.4,164.0),
              (167.4,167.2),(174.5,174.9),(174.4,177.4),(168.6,173.6),
              (161.6,170.5),(154.0,169.7),(145.5,171.5),(140.1,175.6)],1.997,.109),
            ([(349.9,165.7),(351.1,164.8),(355.0,165.6),(356.0,168.8),
              (355.3,176.9),(353.7,178.0),(353.4,173.4),(351.2,170.4)],1.25,.077),
        )):
            poly=[(Y(u),Z(v)) for u,v in shape]
            r.plate(f"R4 satin veil fold {side} {idx+1}",poly,side,profile,profile+shift,LINER,.055)
        for idx,u in enumerate((145.5,157.8)):
            # Tiny folded creases produce broken light within the rear opening.
            uv=[(u-1.55,168.7),(u-.6,165.1),(u+.65,164.7),(u+1.33,167.7),
                (u+.75,170.25),(u-.5,170.45)]
            r.plate(f"R4 veil highlight {side} {idx+1}",[(Y(j),Z(k)) for j,k in uv],
                    side,2.11,2.154,BAND,.048)


def flanks():
    for side in (-1,1):
        top_dots=[("round",v) for v in REF["upper_dimples"]]
        main=[("main",v) for v in REF["main_windows"]]
        low_dots=[("round",v) for v in REF["lower_dimples"]]
        slits=[("low",v) for v in REF["lower_slits"]]
        body_panel(side,"planar shoulder",60,400,shoulder,upper_break,surface,[],r.COAT,.145)
        body_panel(side,"upper folded shoulder",60,400,upper_break,flank_top,surface,top_dots,r.COAT,.155,
                   detail=(lambda u:upper_break(u)+.59,lambda u:upper_break(u)+1.25))
        body_panel(side,"broad satin flank",60,400,flank_top,flank_foot,surface,main,r.COAT,.171)
        body_panel(side,"rolled lower edge",60,400,flank_foot,lower_fold,surface,low_dots,r.COAT,.152,
                   detail=(lambda u:lower_fold(u)-.75,))
        body_panel(side,"turned underface",60,400,lower_fold,bottom,surface,slits,r.COAT,.155)
        # The lower rear tip runs back into the curved receiver cheek. The
        # upper flank spans that join in one line, avoiding a visible cuff.
        outline=[(67,186),(75,185.4),(81,187.1),(85.5,190.1),(96.5,191.9),
                 (112.8,193.5),(114.8,196.2),(112.2,198.0),(107.5,198.9),
                 (105.2,200.5),(101.5,206),(98.7,207),(91.3,206.7),
                 (86.5,205.0),(84.2,202.0),(80.6,199.6),(73.6,198.7),(67,197.9)]
        r.plate(f"R4 swept lower heel {side}",[(Y(u),Z(v)) for u,v in outline],side,1.83,2.20,r.COAT,.037)
        r.disc(f"R4 heel medallion {side}",side,Y(95.0),Z(201.0),.426,2.207)
        u,v=333.2,151.4
        r.disc(f"R4 front shoulder medallion {side}",side,Y(u),Z(v),.41,surface(u,v))
    curve=[]
    for u in STEPS:
        z=Z(bottom(u))
        w=surface(u,bottom(u))
        curve.append((Y(u),[(w,z),(w-.12,z-.047),(w-.32,z-.072),
                            (-w+.32,z-.072),(-w+.12,z-.047),(-w,z)]))
    r.loft("R4 slender underside",curve,BAND,.009)


crest_v=interp([(60,135.6),(66,135.9),(77,137.3),(91,137.5),(100,135.8),(103,132),(106,125.8),
                (109,119.1),(113,115.1),(120,114.3),(176,115.1),(222,116.25),
                (239,118.5),(254,119.0),(289,120),(317,121.4),(331,124.3),
                (342,128),(357,136.8),(371,144.1),(381,149.4),(389,151.2),
                (395,151.4),(400,151.6)])


def roofline(u):
    return min(crest_v(u),shoulder(u)-1.55)


def upper_skin():
    def band_top(u):
        return roofline(u)+(shoulder(u)-roofline(u))*.33
    def band_base(u):
        return shoulder(u)-(shoulder(u)-roofline(u))*.116
    def back_width(u):
        return pick(u,[(60,1.58),(103,1.67),(112,1.79),(146,1.91),(230,1.91),
                       (240,1.80),(258,1.48),(305,1.34),(349,1.19),(400,1.06)])
    def panel_x(u,v):
        upper,base=band_top(u),band_base(u)
        t=max(0.,min(1.,(v-upper)/(base-upper)))
        return back_width(u)+.084*t
    for side in (-1,1):
        # The wide upper plate in R3 is divided into a raised narrow lip, a
        # deep graphite reveal and a swept shoulder ledge above the sidewall.
        slots=[("upper",(174.5,132.1,213.2,137.3)),("upper",(224.0,132.45,262.3,137.3)),
               ("upper",(273.0,132.65,309.5,137.4))]
        body_panel(side,"inset dorsal shadow band",60,400,band_top,band_base,panel_x,slots,BAND,.075,
                   edge_tone=LINER)
        def shoulder_lip(u,v):
            amt=(v-band_base(u))/max(.01,shoulder(u)-band_base(u))
            return panel_x(u,band_base(u))*(1-amt)+(surface(u,shoulder(u)))*amt
        body_panel(side,"swept shoulder ledge",60,400,band_base,shoulder,shoulder_lip,[],r.COAT,.095)
    sections=[];backs=[]
    for u in sorted(set(STEPS)|{229.65,231,232}):
        top=roofline(u); btop=band_top(u); bbase=band_base(u); w=back_width(u)
        # A convex shoulder leaves only a fine visible flat at the crest.
        half=[(w+.04,Z(btop)),(w+.044,Z(btop)-.035),(w+.00,Z(btop)-.051),
              (w-.12,Z(top+(btop-top)*.61)),(w-.38,Z(top+(btop-top)*.30)),
              (w-.68,Z(top+(btop-top)*.08)),(max(.30,w-.91),Z(top))]
        sections.append((Y(u),half+[(-x,z) for x,z in reversed(half)]))
        width_inner = (pick(u,[(60,1.52),(108,1.48),(115,1.745),(230.0,1.745),(232,1.48),
                                (250,1.06),(305,1.04),(340,.94),(400,.74)]))
        half_back=[(width_inner-.13,Z(btop+.4)),(width_inner,Z(btop+1.45)),
                   (width_inner+.028,Z(bbase-.28)),(width_inner-.14,Z(shoulder(u)+2))]
        backs.append((Y(u),half_back+[(-x,z) for x,z in reversed(half_back)]))
    r.loft("R4 narrow cambered crown",sections,BAND,.008)
    r.loft("R4 dorsal fabric underlay",backs,LINER,.014)
    for j in range(16):
        u=142+j*12.85
        # A dark small rounded scale against a continuous fine crest.
        w=pick(u,[(142,.84),(225,.85),(315,.72),(340,.60)])
        t=roofline(u)
        if u>334:break
        rings=[]
        for du,k in ((0.,.70),(1.1,.97),(2.1,1.),(6.7,1.),(7.7,.91),(8.3,.65)):
            z=Z(roofline(u+du))-.017
            ring=[(w*k-.08,z-.036),(w*k,z+.022),(w*k-.026,z+.094),(w*k-.14,z+.133),
                  (-w*k+.14,z+.133),(-w*k+.026,z+.094),(-w*k,z+.022),(-w*k+.08,z-.036)]
            rings.append((Y(u+du),ring))
        r.loft(f"R4 crest scale {j+1:02}",rings,BAND,.014)
    for side in (-1,1):
        stations=[]
        for u,offset,cap in [(64,.68,.20),(72,1,.72),(88,1.27,.88),(99,1.63,.86),
                (111,1.86,.84),(123,1.98,.82),(135,2.45,.72),(139.5,3.36,.65),
                (143.1,4.26,.43),(145,4.46,.12)]:
            mid=shoulder(u)+offset
            surface_line=[(mid+.44*cap,-.028),(mid+.44*cap,.012*cap),
                          (mid+.05*cap,.059*cap),(mid-.52*cap,.037*cap),(mid-.54*cap,-.028)]
            stations.append((Y(u),[(side*(surface(u,v)+relief),Z(v)) for v,relief in surface_line]))
        r.loft(f"R4 descending heel return {side}",stations,BAND,.014)
    sections=[]
    for u in (396.3,397.6,399.05,400):
        h=shoulder(u); b=bottom(u); m=flank_foot(u)
        left=[(surface(u,b)-.14,Z(b)-.018),(surface(u,b),Z(b)),(surface(u,m),Z(m)),
              (surface(u,flank_top(u)),Z(flank_top(u))),(surface(u,h),Z(h)),
              (back_width(u),Z(band_base(u))),(back_width(u)-.44,Z(roofline(u)))]
        sections.append((Y(u),left+[(-x,z) for x,z in reversed(left)]))
    r.loft("R4 rolled short terminal face",sections,BAND,.020)
    def round_face(radius):
        return [(radius*cos(i*2*pi/48),5.02+radius*sin(i*2*pi/48)) for i in range(48)]
    r.loft("R4 graphite end bead",[(Y(399.0),round_face(1.085)),(Y(400.50),round_face(1.055)),
                                    (Y(401.20),round_face(1.00))],BAND,.023)


def materials():
    r.FINISH={name:bpy.data.materials[name] for name in (r.COAT,r.POLY,r.STEEL)}
    for name in (BAND,LINER):
        mat=r.FINISH[r.COAT].copy()
        mat.name=name
        for node in mat.node_tree.nodes:
            if node.type!="TEX_IMAGE":continue
            if "BaseColor" in node.image.name: key="BaseColor"
            elif "ORM" in node.image.name: key="ORM"
            else:continue
            filename=f"T_{name}_R4_{key}.png"
            path=ART/"R4/Surface"/filename
            if not path.exists():path=OUT/"FinishProof"/filename
            image=bpy.data.images.load(str(path),check_existing=True)
            image.colorspace_settings.name="sRGB" if key=="BaseColor" else "Non-Color"
            image.pack()
            node.image=image
        mat.node_tree.nodes["Normal Map"].inputs["Strength"].default_value=.33 if name==BAND else .23
        mat.diffuse_color=(.019,.022,.030,1) if name==BAND else (.027,.032,.039,1)
        r.FINISH[name]=mat


def build():
    OUT.mkdir(exist_ok=True,parents=True)
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    old=bpy.data.collections["02 Photo-matched fore exterior"]
    for o in list(old.objects):bpy.data.objects.remove(o,do_unlink=True)
    bpy.data.collections.remove(old)
    materials()
    r.collection("02 Layered Black Falcon fore exterior")
    flanks()
    liners()
    upper_skin()
    for part in r.GROUP.objects:
        uv=part.data.uv_layers.active
        frequency=3.9 if "veil" in part.name or "underlay" in part.name else 2.6
        for corner in uv.data:corner.uv*=frequency
    bpy.context.preferences.filepaths.save_version=0
    parts=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:p.select_set(True)
    bpy.context.view_layer.objects.active=parts[0]
    master=OUT/"AKM_BlackFalcon_R4_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master))
    bpy.ops.object.join()
    obj=bpy.context.view_layer.objects.active
    obj.name=obj.data.name=r.STEM
    tri=obj.modifiers.new("Game triangles","TRIANGULATE");tri.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=tri.name)
    bpy.ops.export_scene.fbx(filepath=str(OUT/(r.STEM+".fbx")),use_selection=True,object_types={"MESH"},
        axis_forward="-Y",axis_up="Z",apply_unit_scale=True,mesh_smooth_type="FACE",use_tspace=True,
        bake_anim=False,path_mode="STRIP")
    bpy.ops.export_scene.gltf(filepath=str(OUT/(r.STEM+".glb")),export_format="GLB",use_selection=True,
        export_texcoords=True,export_normals=True,export_tangents=True,export_animations=False,
        export_cameras=False,export_lights=False)
    occlusion=module_at("bf_glb_occlusion",AKM/"BlackFalconR2/Body/material_study.py")
    occlusion.OUT=OUT
    occlusion.bind_occlusion()
    receipt=json.loads((ART/"R3/PocketFinish/mesh.json").read_text(encoding="utf8"))
    for key in ("geometry_check","surface_refinement","sha256"):
        receipt.pop(key,None)
    receipt.update(version="R4",source=str(master),master=master.name,finish_source=str(SOURCE),
                   triangles=len(obj.data.polygons),editable_parts=len(parts),
                   material_slots=[m.name for m in obj.data.materials],
                   surface_structure="Pierced exterior face, detached waved shadow veil, rolled underface, convex narrow crown, inset shadow band and swept junction. Invisible side inferred.",
                   art_only=True)
    receipt["sha256"]={k:hashlib.sha256((OUT/receipt[k]).read_bytes()).hexdigest() for k in ("master","fbx","glb")}
    (OUT/"export.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    build()
