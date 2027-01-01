"""Build blade-local contact maps from render LOD0 and the filament material.

Run once via Tools/Build/Invoke-UEPython.ps1. No world, preview, or source mesh edits.
"""
import bisect
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Build"))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)

ROOT = Path(u.Paths.project_dir()).resolve()
OUT = ROOT / "Content/ColdSteelData/ElectrifiedSurfacesV4"
MAT = "/Game/Weapons/ElectrifiedMelee/SurfaceDischarge/M_ElectrifiedSurface"
SRC = ROOT / "SourceAssets/ElectrifiedSurface20261230/SurfaceDischarge.hlsl"
ROWS, COLS, STEPS = 161, 80, 64


def slice_blade(path):
    mesh = u.load_asset(path)
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError("Missing blade " + path)
    dm, result = u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(
        mesh, u.DynamicMesh(), u.GeometryScriptCopyMeshFromAssetOptions(),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=0))
    if result != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError("Cannot extract " + path)
    query, arrays = u.GeometryScript_MeshQueries, u.GeometryScript_List
    _, pts, _ = query.get_all_vertex_positions(dm, False)
    _, tri, _ = query.get_all_triangle_indices(dm, False)
    v = [(p.x,p.y,p.z) for p in arrays.convert_vector_list_to_array(pts)]
    lo, hi = min(p[2] for p in v), max(p[2] for p in v)
    # Actual blade module, excluding the socket seam and the singular tip.
    z = [lo+(hi-lo)*(.045+.94*i/(ROWS-1)) for i in range(ROWS)]
    slices = [[] for _ in z]
    for f in arrays.convert_triangle_list_to_array(tri):
        a,b,c = sorted((v[int(f.x)],v[int(f.y)],v[int(f.z)]), key=lambda p:p[2])
        if c[2]-a[2] < 1.e-7:
            continue
        for i in range(bisect.bisect_left(z,a[2]),bisect.bisect_left(z,c[2])):
            t = (z[i]-a[2])/(c[2]-a[2])
            p,q = (a,b) if z[i]<b[2] else (b,c)
            s = (z[i]-p[2])/(q[2]-p[2])
            slices[i].append((a[0]+t*(c[0]-a[0]), a[1]+t*(c[1]-a[1]),
                              p[0]+s*(q[0]-p[0]), p[1]+s*(q[1]-p[1])))
    nonempty = [i for i,cut in enumerate(slices) if cut]
    if not nonempty:
        raise RuntimeError("No blade sections: "+path)
    wide_y = sum(max(e[1] for e in cut)-min(e[1] for e in cut) for cut in slices if cut) > sum(
        max(e[0] for e in cut)-min(e[0] for e in cut) for cut in slices if cut)
    rings, lengths = [], []
    for i,cut in enumerate(slices):
        if not cut:
            cut = slices[min(nonempty,key=lambda j:abs(j-i))]
        points, length = perimeter(cut,wide_y)
        rings.append(points if slices[i] else [(x,y,1.) for x,y,_ in points])
        lengths.append(length)
    return mesh.get_path_name(),z,rings,lengths,wide_y


def perimeter(cut, wide_y):
    # Trace both faces of a slice. Taking only the convex hull would fill
    # fullers, flatten bevels and turn open slots into false contact points.
    if wide_y:
        cut = [(y,-x,v,-u0) for x,y,u0,v in cut]
    lo = min(min(a,c) for a,b,c,d in cut)
    hi = max(max(a,c) for a,b,c,d in cut)
    xx = [lo+(hi-lo)*i/STEPS for i in range(STEPS+1)]
    yy = [[] for _ in xx]
    for a,b,c,d in cut:
        if a>c:
            a,b,c,d = c,d,a,b
        for i in range(bisect.bisect_left(xx,a-1.e-7),bisect.bisect_right(xx,c+1.e-7)):
            if c-a<1.e-7:
                yy[i].extend((b,d))
            else:
                yy[i].append(b+(d-b)*min(1.,max(0.,(xx[i]-a)/(c-a))))
    valid = [i for i,v in enumerate(yy) if v]
    def hit(i, fn):
        if yy[i]:
            return (xx[i],fn(yy[i]),0.)
        l = max((j for j in valid if j<i),default=valid[0])
        r = min((j for j in valid if j>i),default=valid[-1])
        return (xx[i],fn(yy[l])+(fn(yy[r])-fn(yy[l]))*(i-l)/max(1,r-l),1.)
    upper = [hit(i,max) for i in range(STEPS,-1,-1)]
    lower = [hit(i,min) for i in range(STEPS+1)]
    seam = (hi,.5*(upper[0][1]+lower[-1][1]),0.)
    loop = [seam]+upper+lower+[seam]
    distances = [0.]
    for a,b in zip(loop,loop[1:]):
        distances.append(distances[-1]+math.hypot(a[0]-b[0],a[1]-b[1]))
    result = []
    for i in range(COLS):
        t = distances[-1]*i/COLS
        j = min(len(loop)-2,bisect.bisect_right(distances,t)-1)
        s = (t-distances[j])/max(1.e-8,distances[j+1]-distances[j])
        x,y,gap = [a+(b-a)*s for a,b in zip(loop[j],loop[j+1])]
        result.append((-y,x,gap) if wide_y else (x,y,gap))
    return result,distances[-1]


def encode(path):
    name,z,grid,lengths,wide_y = slice_blade(path)
    key = name.encode("utf-8")
    data = bytearray(struct.pack("<4sHHffII",b"EBS4",ROWS,COLS,z[0],z[-1],int(wide_y),len(key)))
    data.extend(key)
    for i,row in enumerate(grid):
        data.extend(struct.pack("<f",lengths[i]))
        left,right = max(0,i-1),min(ROWS-1,i+1)
        dz = z[right]-z[left]
        for j,(x,y,gap) in enumerate(row):
            a,b = row[j-1],row[(j+1)%COLS]
            p,q = grid[left][j],grid[right][j]
            dx,dy = b[0]-a[0],b[1]-a[1]
            n = (dy*dz,-dx*dz,dx*(q[1]-p[1])-dy*(q[0]-p[0]))
            inv = 127./max(1.e-9,math.sqrt(sum(t*t for t in n)))
            data.extend(struct.pack("<ffbbbB",x,y,*(round(t*inv) for t in n),round(gap*255)))
    return name,data


def filament():
    lib = u.MaterialEditingLibrary
    directory,name = MAT.rsplit("/",1)
    u.EditorAssetLibrary.make_directory(directory)
    material = u.AssetToolsHelpers.get_asset_tools().create_asset(name,directory,u.Material,u.MaterialFactoryNew())
    if not material:
        raise RuntimeError("Cannot create "+MAT)
    for k,v in dict(blend_mode=u.BlendMode.BLEND_ADDITIVE, shading_model=u.MaterialShadingModel.MSM_UNLIT,
                    two_sided=True, enable_responsive_aa=True, disable_depth_test=False).items():
        material.set_editor_property(k,v)
    def node(cls,**params):
        item = lib.create_material_expression(material,cls)
        for k,v in params.items():
            item.set_editor_property(k,v)
        return item
    inputs = dict(ArcUV=node(u.MaterialExpressionTextureCoordinate,coordinate_index=0),
                  Stroke=node(u.MaterialExpressionTextureCoordinate,coordinate_index=1),
                  Clock=node(u.MaterialExpressionTime), Exposure=node(u.MaterialExpressionEyeAdaptation))
    custom = node(u.MaterialExpressionCustom,code=SRC.read_text(encoding="utf-8"),
                  output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,description="Surface discharge | filament and corona")
    pins = []
    for key in inputs:
        pin = u.CustomInput()
        pin.set_editor_property("input_name",key)
        pins.append(pin)
    custom.set_editor_property("inputs",pins)
    for key,item in inputs.items():
        if not lib.connect_material_expressions(item,"",custom,key):
            raise RuntimeError("Cannot connect "+key)
    depth = node(u.MaterialExpressionDepthFade,fade_distance_default=.045)
    if not lib.connect_material_property(custom,"",u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Emissive output")
    if not lib.connect_material_property(depth,"",u.MaterialProperty.MP_OPACITY):
        raise RuntimeError("Depth fade output")
    responsive = node(u.MaterialExpressionTemporalResponsivenessOutput)
    if not lib.connect_material_expressions(node(u.MaterialExpressionConstant,r=1.),"",responsive,
                                            str(lib.get_material_expression_input_names(responsive)[0])):
        raise RuntimeError("Temporal output")
    lib.recompile_material(material)
    if not u.EditorAssetLibrary.save_loaded_asset(material,False):
        raise RuntimeError("Cannot save "+MAT)


def main():
    if u.EditorAssetLibrary.does_asset_exist(MAT) or OUT.exists():
        raise RuntimeError("Preserve previous surface batch. Use a new output version.")
    inputs = {}
    for f in sorted((ROOT/"Content/ColdSteelData").glob("*-modules.json")):
        if f.name=="tactical-hatchet-modules.json":
            continue
        d=json.loads(f.read_text(encoding="utf-8-sig"))
        blade=d.get("slots",{}).get("blade_1",{})
        if blade and d.get("root_slot","blade_1")=="blade_1":
            inputs[f.name]={k:v["mesh"] for k,v in blade.items()}
    payloads, entries = {}, []
    for path in sorted({m for choices in inputs.values() for m in choices.values()}):
        name,data=encode(path)
        filename=name.rsplit(".",1)[-1]+".ebs"
        if filename in payloads:
            raise RuntimeError("Overlapping mesh names: "+filename)
        payloads[filename]=data
        entries.append(dict(mesh=name,file=filename,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
    filament()
    OUT.mkdir(parents=True,exist_ok=False)
    for filename,data in payloads.items():
        (OUT/filename).write_bytes(data)
    receipt=ROOT/"Saved/ElectrifiedMelee/surface-v4-20261230.json"
    receipt.parent.mkdir(parents=True,exist_ok=True)
    receipt.write_text(json.dumps(dict(material=MAT,inputs=inputs,meshes=entries,rows=ROWS,cols=COLS,
                                       source="installed render LOD0",runtime_tested=False),indent=2),encoding="utf-8")
    u.log(f"ELECTRIFIED_SURFACE_SAVED {MAT} {len(entries)} meshes {ROWS}x{COLS}")


main()
