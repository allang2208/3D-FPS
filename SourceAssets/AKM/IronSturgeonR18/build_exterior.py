"""Round the stock collar into its woven cheeks and finish the raked fore-end seam."""
import importlib.util
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
AKM = HERE.parent
sys.path.insert(0, str(HERE))
from fore_trim import finish_fore_seam

sys.path.insert(0, str(AKM / "IronSturgeonR14"))
from stock_trim import _swatch

spec = importlib.util.spec_from_file_location("red_ridge_game_export", AKM / "IronSturgeonR14/build_exterior.py")
game_export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(game_export)

COLLAR = "R15 | Inline graphite stock collar"


def quadrant(outer, next_lower, center, top, side):
    """Rounded return with a flat crown tangent and the original side tangent."""
    half = abs(outer.x-center)
    depth = top-outer.z
    tangent = (next_lower.x-outer.x)/(next_lower.z-outer.z)
    a = Vector((center+side*.60*half, outer.y, top))
    b = Vector((center+side*.82*half, outer.y, top))
    c = Vector((outer.x+tangent*.43*depth, outer.y, outer.z+.43*depth))
    def at(t):
        s=1.-t
        return a*(s*s*s)+b*(3*s*s*t)+c*(3*s*t*t)+outer*(t*t*t)
    return [at(t) for t in (0.,.20,.41,.62,.80,.93)]


def carbon_uv(y, start, py):
    return ((1745.+(y-start)*2760.)/2172., 1.-(py-240.)/543.)


def resurface_collar(obj, layers):
    old=obj.data
    source_count=20
    rows=[v.co.copy() for v in old.vertices]
    if len(rows)%source_count:
        raise ValueError("Expected the R16 folded-cheek collar rings")
    old_rows=[rows[i:i+source_count] for i in range(0,len(rows),source_count)]
    original_uv=old.uv_layers.active
    original_normals=[n.vector.copy() for n in old.corner_normals]
    rings=[]
    top_maps=[]
    for row in old_rows:
        center=(row[0].x+row[1].x)*.5
        top=(row[0].z+row[1].z)*.5
        right,left=row[3],row[18]
        # Keep the entire side band (including both boundaries of the wine
        # and copper strips) intact for the separate fitted wood artwork.
        bottom=row[3:19]
        lc=quadrant(left,row[17],center,top,-1)
        rc=quadrant(right,row[4],center,top,1)
        upper=[left,*reversed(lc),Vector((center,left.y,top)),*rc,right]
        ring=bottom+upper[1:-1]
        rings.append(ring)
        # Unfold the projection over each rounded edge. The outermost UVs
        # are the exact edge coordinates of the existing lateral carbon.
        middle=len(upper)//2
        def py_along(path):
            length=[0.]
            for a,b in zip(path,path[1:]):
                length.append(length[-1]+(b-a).length)
            edge=285.+(top-path[0].z)*2760.
            scale=min(2760.,(edge-272.)/length[-1])
            return [edge-scale*d for d in length]
        left_py=py_along(upper[:middle+1])
        right_py=py_along(upper[middle:][::-1])
        top_maps.append(left_py+list(reversed(right_py[:-1])))

    n=len(rings[0])
    start=rings[0][0].y
    verts=[p for ring in rings for p in ring]
    faces=[]; uv_faces=[]; slots=[]; normals=[]
    fabric=old.materials.find(layers.name)
    if fabric<0:
        raise ValueError("R16 appearance slot is missing from the stock collar")
    def crown_normal(i,k):
        ring=rings[i]
        across=(ring[(k+1)%n]-ring[k]).normalized()+(ring[k]-ring[k-1]).normalized()
        along=rings[min(i+1,len(rings)-1)][k]-rings[max(0,i-1)][k]
        return across.cross(along).normalized()
    for i in range(len(rings)-1):
        for k in range(n):
            other=(k+1)%n
            corners=((i,k),(i,other),(i+1,other),(i+1,k))
            faces.append([r*n+j for r,j in corners])
            if k<15:
                face=old.polygons[i*source_count+k+3]
                slots.append(face.material_index)
                uv_faces.append([tuple(original_uv.data[loop].uv) for loop in face.loop_indices])
                normals.append([crown_normal(r,j) if j in (0,15) else original_normals[loop]
                                for (r,j),loop in zip(corners,face.loop_indices,strict=True)])
            else:
                slots.append(fabric)
                uv_faces.append([carbon_uv(rings[r][j].y,start,top_maps[r][j-15 if j else -1])
                                 for r,j in corners])
                normals.append([crown_normal(r,j) for r,j in corners])
    for r,reverse in ((0,True),(len(rings)-1,False)):
        ids=list(range(n))
        if reverse: ids.reverse()
        faces.append([r*n+j for j in ids])
        slots.append(old.materials.find("RR_HexReliefFinish"))
        cap_top=max(p.z for p in rings[r])
        uv_faces.append([_swatch("graphite",.5+rings[r][j].x*20.,.5+(rings[r][j].z-cap_top+.012)*24.)
                         for j in ids])
        normals.append([Vector((0,-1 if reverse else 1,0)) for _ in ids])
    mesh=bpy.data.meshes.new("Inline collar | woven rolled crown")
    mesh.from_pydata(verts,[],faces)
    for mat in old.materials: mesh.materials.append(mat)
    mesh.update()
    uv=mesh.uv_layers.new(name=original_uv.name)
    for f,idx,xy in zip(mesh.polygons,slots,uv_faces,strict=True):
        f.material_index=idx
        f.use_smooth=True
        for loop,coord in zip(f.loop_indices,xy,strict=True): uv.data[loop].uv=coord
    mesh.normals_split_custom_set([n for face in normals for n in face])
    mesh.update()
    obj.data=mesh
    return {"part":obj.name,"surface":"rolled R16 woven crown and two blended upper flanks",
            "profile_reference":"original crest height and existing outside wine edges at every R17 collar station"}


def author(archive):
    source=archive/"R17_ReferenceFinishInline"
    destination=archive/"R18_SeamContinuity"
    destination.mkdir(parents=True,exist_ok=True)
    stem="AKM_RedRidge_R18"
    master=source/"AKM_RedRidge_R17_Master.blend"
    previous=json.loads((source/"R17_SurfaceReady.json").read_text(encoding="utf8"))
    bpy.ops.wm.open_mainfile(filepath=str(master))
    parts={obj.name:obj for obj in bpy.context.scene.objects if obj.type=="MESH"
           and not any(group.name.startswith("90 ") for group in obj.users_collection)}
    graphite=bpy.data.materials["RR_HexReliefFinish"]
    layers=bpy.data.materials["RR_ReferenceLayers"]
    seam=finish_fore_seam(parts,graphite,layers)
    crown=resurface_collar(parts[COLLAR],layers)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active=parts[COLLAR]
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(destination/(stem+"_Master.blend")),relative_remap=True)
    triangles,slots,repairs,slivers=game_export.export_game(list(parts.values()),destination,stem)
    data={key:previous[key] for key in ("reference_parts","forward_length_factor","donor_landmarks",
                                        "sockets","sockets_mesh_local_cm")}
    data.update(revision="R18_SeamContinuity",source=master.as_posix(),fbx=stem+"_Exterior.fbx",
                glb=stem+"_Exterior.glb",triangles=triangles,material_slots=slots,editable_parts=len(parts),
                tangent_uv_repairs=repairs,collapsed_export_faces=slivers,fore_seam=seam,stock_collar=crown)
    marker=destination/"R18_SurfaceReady.json"
    pending=marker.with_suffix(".tmp")
    pending.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    pending.replace(marker)
    print(f"R18_BODY_READY parts={len(parts)} slots={slots} triangles={triangles}",flush=True)


if __name__=="__main__":
    author(Path(sys.argv[sys.argv.index("--")+1]).resolve())
