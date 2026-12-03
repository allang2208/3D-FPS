"""Build the Red Ridge display rails on the actual R18 surfaces and export both sight poses."""
import json
import math
from pathlib import Path
import runpy
import sys

import bpy
from mathutils import Vector


AKM = Path(__file__).resolve().parents[1]
export_game = runpy.run_path(str(AKM / "IronSturgeonR14/build_exterior.py"))["export_game"]
swatch = runpy.run_path(str(AKM / "IronSturgeonR14/stock_trim.py"))["_swatch"]
FINISH = "RR_HexReliefFinish"
LAYERS = "RR_ReferenceLayers"
STEM = "AKM_RedRidge_R19"
SCALE = .985
OPTIC_HEIGHT = (.113 - .014) / SCALE  # Existing game optic-foot surface in donor coordinates.
OPTIC_POSITION = (0., -.034, OPTIC_HEIGHT)
LOWER_POSITION = (0., -.2325, -.01235)


def ue_local(co):
    x, y, z = co
    return [100 * (SCALE*x + .0008), -100 * (SCALE*y - .066), 100 * (SCALE*z + .014)]


def collection(name):
    result = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(result)
    return result


class Skin:
    """Sample the uppermost or lowermost visible R18 shell underneath each foot."""
    def __init__(self, parts):
        graph = bpy.context.evaluated_depsgraph_get()
        self.surfaces = []
        for obj in parts:
            if obj.name.startswith(("Front visor | ", "Rear shoulders | ")):
                continue
            surface = obj.evaluated_get(graph)
            self.surfaces.append((surface, surface.matrix_world.inverted()))

    def at(self, x, y, sign):
        hits = []
        origin = Vector((x,y,sign))
        direction = Vector((0,0,-sign))
        for obj, inverse in self.surfaces:
            yes, point, _, _ = obj.ray_cast(inverse @ origin, inverse.to_3x3() @ direction)
            if yes:
                hits.append((obj.matrix_world @ point).z)
        if not hits:
            raise ValueError(f"No R18 shell for {x:.5f}, {y:.5f}, {sign}")
        return (max if sign == 1 else min)(hits)


def finish_uv(kind, u, v):
    if kind == "ember":
        # The R16 copper material stripe, inside its filtered borders.
        return .24+.42*u, .141+.043*v
    return swatch(kind, .12+.76*u, .14+.72*v)


def make_ring_mesh(name, rings, strip_finish, group):
    """Rings wrap from negative X along the exposed face towards positive X."""
    n = len(rings[0])
    vertices = [p for ring in rings for p in ring]
    faces = []
    finishes = []
    for r in range(len(rings)-1):
        for i in range(n):
            j = (i+1) % n
            faces.append((r*n+i,r*n+j,(r+1)*n+j,(r+1)*n+i))
            finishes.append(strip_finish(r,i))
    faces.extend([tuple(reversed(range(n))), tuple(range(len(vertices)-n,len(vertices)))])
    finishes.extend(["graphite","graphite"])
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    # On the underside the section is mirrored in Z. Preserve face winding.
    if mesh.polygons[0].normal.z * (rings[0][0][2]-rings[0][-1][2]) < 0.:
        mesh.flip_normals()
        mesh.update()
    for mat in (FINISH,LAYERS):
        mesh.materials.append(bpy.data.materials[mat])
    uv = mesh.uv_layers.new(name="UVMap")
    for face, kind in zip(mesh.polygons, finishes, strict=True):
        face.material_index = int(kind=="ember")
        normal = face.normal
        long_axis = max((0,1,2),key=lambda i:abs(normal[i]))
        a,b = ((1,2),(0,2),(1,0))[long_axis]
        points = [mesh.vertices[mesh.loops[j].vertex_index].co for j in face.loop_indices]
        # Each facet has its own chart; the normal map on the adjacent bevels
        # retains the same physical texel scale as on the long graphite faces.
        mid = .5*(min(p[a] for p in points)+max(p[a] for p in points))
        cross = .5*(min(p[b] for p in points)+max(p[b] for p in points))
        su = min(15.,.86/max(.001,max(p[a] for p in points)-min(p[a] for p in points)))
        sv = min(34.,.86/max(.001,max(p[b] for p in points)-min(p[b] for p in points)))
        for loop,p in zip(face.loop_indices,points,strict=True):
            uv.data[loop].uv = finish_uv(kind,.5+su*(p[a]-mid),.5+sv*(p[b]-cross))
    obj = bpy.data.objects.new(name,mesh)
    group.objects.link(obj)
    return obj


def foot(name, y0, y1, sign, crown, width, skin, group, inset):
    # Feet meet the existing ridges at both sides. Their tips follow the skin
    # as they descend; the middle deck receives the overlapping cap geometry.
    shoulder = min(.016,(y1-y0)*.19)
    zones = [(y0,.60,.10),(y0+.35*shoulder,.79,.28),(y0+shoulder,.97,.93)]
    stations = max(2,math.ceil((y1-y0-2*shoulder)/.014))
    zones += [(y0+shoulder+(y1-y0-2*shoulder)*i/stations,1.,1.) for i in range(1,stations)]
    zones += [(y1-shoulder,.97,.93),(y1-.35*shoulder,.79,.28),(y1,.60,.10)]
    rings=[]
    for y, scale, rise in zones:
        ring=[]
        # narrow satin return, graphite skirt and a recessed coloured reveal
        for x_relative,z_relative in ((-.66,1.),(.66,1.),(.86,.88),(1.,.53),
                                      (.97,.41),(.91,.31),(.85,.22),(.81,0.),
                                      (-.81,0.),(-.85,.22),(-.91,.31),(-.97,.41),
                                      (-1.,.53),(-.86,.88)):
            x = x_relative*width*scale
            floor=skin.at(x,y,sign)-sign*.00040
            z=floor+(crown-floor)*rise*z_relative
            ring.append((x,y,z))
        rings.append(ring)
    def material(station,index):
        if index in (3,10):
            return "wine"
        if index in (4,9) and inset and .10 < (zones[station][0]-y0)/(y1-y0) < .35:
            return "ember"
        return "satin" if index in (1,13) else "graphite"
    return make_ring_mesh(name,rings,material,group)


def scale_tile(name,y0,y1,sign,z,base,width,group):
    # Shoulder and crown bevels are geometry, including the octagonal ends.
    length=y1-y0
    rings=[]
    for t,w,lip in ((0.,.72,.30),(.08,.89,.12),(.17,1.,0.),
                    (.83,1.,0.),(.92,.89,.12),(1.,.72,.30)):
        ring=[]
        for lateral,depth in ((-.73,0.),(.73,0.),(.90,.12),(1.,.36),
                              (1.,.61),(.78,.83),(.72,1.),(-.72,1.),
                              (-.78,.83),(-1.,.61),(-1.,.36),(-.90,.12)):
            ring.append((lateral*w*width,y0+t*length,z+(base-z)*(depth+lip*(1.-depth))))
        rings.append(ring)
    return make_ring_mesh(name,rings,
        lambda _,i: "satin" if i in (1,11) else ("wine" if i in (4,8) else "graphite"),group)


def rail_group(label,beg,end,tiles,sign,top,width,skin,group):
    depth = .0050 if sign==1 else .0043
    spine = top-sign*depth
    root = foot(f"R19 {label} | contour foot",beg,end,sign,spine,width*1.04,skin,group,True)
    objects = [root]
    inset = min(.013,(end-beg)*.10)
    step=(end-beg-2*inset)/tiles
    for i in range(tiles):
        center=beg+inset+(i+.5)*step
        # A deliberately graphic repeating rhythm around a longer centre tile.
        fraction=.70 if i in (0,tiles-1) else .74
        half=step*fraction*.5
        objects.append(scale_tile(f"R19 {label} | graphite scale {i+1:02}",center-half,center+half,
                                  sign,top,spine-sign*.00035,width,group))
    return objects


def stow_irons(irons,group):
    result=[]
    for obj in irons:
        # The R18 contoured foot remains anchored to the R18 receiver. The
        # coloured facet and contour of each lifted leaf follow it into stow.
        if "Contoured shoulder foot" in obj.name:
            result.append(obj)
            continue
        o=obj.copy()
        o.data=obj.data.copy()
        o.name="R19 Stowed | "+obj.name
        group.objects.link(o)
        world=o.matrix_world.copy()
        inverse=world.inverted()
        front=obj.name.startswith("Front")
        saddle="saddle" in obj.name
        for v in o.data.vertices:
            p=world@v.co
            if saddle:
                anchor=.0818 if front else .0802
                if p.z>anchor:
                    p.z=anchor+(p.z-anchor)*.40
            else:
                anchor=.0876 if front else .0867
                h=max(0.,p.z-anchor)
                # Widen the outer faces of the low folded leaf so the garnet
                # and metal returns remain legible when seen from above.
                direction=1. if p.x>0. else -1.
                if "Central graphite crest" in obj.name:
                    p.y+=.46*h
                else:
                    p.x+=direction*h*(.34 if front else .24)
                p.z=anchor+(p.z-anchor)*(.17 if front else .15)
            v.co=inverse@p
        o.data.update()
        # Old split normals describe the upright pose; regenerate from the
        # stowed facets and retain smooth edges on the source bevel islands.
        if o.data.has_custom_normals:
            o.data.normals_split_custom_set([(0.,0.,0.)]*len(o.data.loops))
        o.hide_set(True)
        result.append(o)
    return result


def inspection_meshes(groups,dest):
    """Actual authored triangles in the importer's frame for optic/iron fit checks."""
    report={}
    graph=bpy.context.evaluated_depsgraph_get()
    for name,objects in groups.items():
        vertices=[]
        triangles=[]
        islands=[]
        for obj in objects:
            evaluated=obj.evaluated_get(graph)
            mesh=evaluated.to_mesh()
            mesh.calc_loop_triangles()
            offset=len(vertices)
            start=len(triangles)
            vertices.extend([[round(a,6) for a in ue_local(evaluated.matrix_world@v.co)] for v in mesh.vertices])
            triangles.extend([[offset+i for i in t.vertices] for t in mesh.loop_triangles])
            islands.append({"object":obj.name,"first_triangle":start,"triangles":len(triangles)-start})
            evaluated.to_mesh_clear()
        report[name]={"vertices":vertices,"triangles":triangles,"islands":islands}
    (dest/"R19_InspectionGeometry.json").write_text(json.dumps(report,separators=(",",":")),encoding="utf8")


def author(root):
    prior=root/"R18_SeamContinuity"
    dest=root/"R19_RailFit"
    dest.mkdir(parents=True,exist_ok=True)
    prev=json.loads((prior/"R18_SurfaceReady.json").read_text(encoding="utf8"))
    master=prior/"AKM_RedRidge_R18_Master.blend"
    bpy.ops.wm.open_mainfile(filepath=str(master))
    originals=[o for o in bpy.context.scene.objects if o.type=="MESH"
               and not any(c.name.startswith("90 ") for c in o.users_collection)]
    irons=[o for o in originals if o.name.startswith(("Front visor |","Rear shoulders |"))]
    shell=[o for o in originals if o not in irons]
    skin=Skin(shell)
    shared=collection("19 Red Ridge | upper and lower display rails")
    clear=collection("19 Red Ridge | optic seated pose")
    fore=rail_group("Upper fore",-.459,-.201,7,1,.09645,.0124,skin,shared)
    upper=rail_group("Upper receiver",-.101,.084,8,1,OPTIC_HEIGHT,.0128,skin,shared)
    lower=rail_group("Lower",-.599,-.299,8,-1,LOWER_POSITION[2],.0130,skin,shared)
    # The five factory grip crowns occupy the same area on the host. Continue
    # the segmented nose with broader pads that can meet their lateral lands.
    lower+=rail_group("Lower grip seat",-.301,-.164,5,-1,LOWER_POSITION[2],.0220,skin,shared)
    folded=stow_irons(irons,clear)
    # The leaf stows on each flank. A narrow centre strip connects the two
    # upper sections only when a game optic is fitted across the rear seat.
    infill=rail_group("Upper stowed insert",-.203,-.099,4,1,OPTIC_HEIGHT,.0081,skin,clear)
    for o in infill:
        o.hide_set(True)
    clear.hide_render=True
    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(dest/(STEM+"_Master.blend")),relative_remap=True)
    groups={"upper_rail_common":fore+upper,"upper_rail_optic_insert":infill,"lower_rail":lower}
    for pose,parts in (("raised",irons),("stowed",folded)):
        for end,key in (("front","Front visor"),("rear","Rear shoulders")):
            groups[pose+"_"+end+"_sight"]=[o for o in parts if key in o.name]
    inspection_meshes(groups,dest)
    data={k:prev[k] for k in ("reference_parts","forward_length_factor","donor_landmarks","sockets","sockets_mesh_local_cm")}
    for socket,tag,co in (("RR_VisualOpticSeat","upper_rail_datum",OPTIC_POSITION),
                          ("RR_VisualLowerRail","lower_rail_datum",LOWER_POSITION)):
        data["sockets"][socket]=tag
        data["donor_landmarks"][tag]=list(co)
        data["sockets_mesh_local_cm"][socket]=ue_local(co)
    for mode,parts in (("Exterior",originals+fore+upper+lower),
                       ("OpticClear",shell+fore+upper+lower+folded+infill)):
        stem=STEM if mode=="Exterior" else STEM+"_"+mode
        tris,slots,uv_repairs,collapsed=export_game(parts,dest,stem)
        name=STEM+"_"+mode
        for ext in (".fbx",".glb"):
            original=dest/(stem+"_Exterior"+ext)
            if original.name!=name+ext:
                original.replace(dest/(name+ext))
        data[mode]={"fbx":name+".fbx","glb":name+".glb","triangles":tris,"material_slots":slots,
                    "tangent_uv_repairs":uv_repairs,"collapsed_export_faces":collapsed}
    data.update(revision="R19_RailFit",source=str(master),fbx=STEM+"_Exterior.fbx",
                glb=STEM+"_Exterior.glb",triangles=data["Exterior"]["triangles"],
                editable_parts=len(originals)+len(fore+upper+lower),material_slots=data["Exterior"]["material_slots"],
                inspection_mesh="R19_InspectionGeometry.json",
                groups={key:[o.name for o in objects] for key,objects in groups.items()},
                lower_layout="The narrow fore rail widens into five graphite pads above the fitted grip crowns.")
    stamp=dest/"R19_SurfaceReady.json"
    tmp=stamp.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    tmp.replace(stamp)
    print("R19_SURFACE_READY",data["Exterior"],data["OpticClear"],flush=True)


if __name__=="__main__":
    author(Path(sys.argv[sys.argv.index("--")+1]).resolve())
